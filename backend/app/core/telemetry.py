from collections import Counter, deque
from datetime import datetime, timezone
import math
import os
import platform
import shutil
import socket
import sys
from threading import Lock
import threading
import time
from typing import Any


_CPU_SAMPLE_LOCK = Lock()
_LAST_PROC_CPU_TOTAL: int | None = None
_LAST_PROC_CPU_IDLE: int | None = None


def _read_linux_cpu_percent() -> float | None:
    """Compute host CPU usage % from /proc/stat deltas without blocking."""
    global _LAST_PROC_CPU_TOTAL, _LAST_PROC_CPU_IDLE
    try:
        with open("/proc/stat", "r", encoding="utf-8") as fh:
            first_line = fh.readline().strip()
        if not first_line.startswith("cpu "):
            return None
        parts = [int(v) for v in first_line.split()[1:]]
        idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
        total = sum(parts)
        with _CPU_SAMPLE_LOCK:
            prev_total = _LAST_PROC_CPU_TOTAL
            prev_idle = _LAST_PROC_CPU_IDLE
            _LAST_PROC_CPU_TOTAL = total
            _LAST_PROC_CPU_IDLE = idle
        if prev_total is None or prev_idle is None:
            return None
        delta_total = total - prev_total
        delta_idle = idle - prev_idle
        if delta_total <= 0:
            return 0.0
        used_pct = (1.0 - (delta_idle / delta_total)) * 100.0
        return round(max(0.0, min(100.0, used_pct)), 1)
    except OSError:
        return None


def _read_linux_memory_info() -> dict[str, float | None]:
    """Read process RSS and system RAM from /proc on Linux (graceful None fallback elsewhere)."""
    process_rss_mb: float | None = None
    system_total_mb: float | None = None
    system_available_mb: float | None = None
    system_used_mb: float | None = None
    system_used_percent: float | None = None

    try:
        with open("/proc/self/status", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    kb = int(line.split()[1])
                    process_rss_mb = round(kb / 1024.0, 2)
                    break
    except (OSError, ValueError, IndexError):
        pass

    try:
        meminfo: dict[str, int] = {}
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                key, _, rest = line.partition(":")
                if key in ("MemTotal", "MemAvailable", "MemFree"):
                    meminfo[key] = int(rest.strip().split()[0])
        total_kb = meminfo.get("MemTotal")
        avail_kb = meminfo.get("MemAvailable", meminfo.get("MemFree"))
        if total_kb and total_kb > 0 and avail_kb is not None:
            used_kb = max(0, total_kb - avail_kb)
            system_total_mb = round(total_kb / 1024.0, 1)
            system_available_mb = round(avail_kb / 1024.0, 1)
            system_used_mb = round(used_kb / 1024.0, 1)
            system_used_percent = round((used_kb / total_kb) * 100.0, 1)
    except (OSError, ValueError, IndexError):
        pass

    return {
        "process_rss_mb": process_rss_mb,
        "system_total_mb": system_total_mb,
        "system_available_mb": system_available_mb,
        "system_used_mb": system_used_mb,
        "system_used_percent": system_used_percent,
    }


def _read_disk_usage() -> dict[str, float | None]:
    try:
        path = os.path.abspath(os.sep)
        usage = shutil.disk_usage(path)
        gb = 1024.0**3
        used_pct = (usage.used / usage.total) * 100.0 if usage.total > 0 else 0.0
        return {
            "total_gb": round(usage.total / gb, 2),
            "used_gb": round(usage.used / gb, 2),
            "free_gb": round(usage.free / gb, 2),
            "used_percent": round(used_pct, 1),
        }
    except OSError:
        return {
            "total_gb": None,
            "used_gb": None,
            "free_gb": None,
            "used_percent": None,
        }


def _read_db_pool_metrics(engine: Any) -> dict[str, Any]:
    pool = getattr(engine, "pool", None)
    if pool is None:
        return {"pool_type": "unknown", "size": None, "checked_in": None, "checked_out": None, "overflow": None}

    def _safe_int(attr: str) -> int | None:
        fn = getattr(pool, attr, None)
        if callable(fn):
            try:
                return int(fn())
            except Exception:
                return None
        return None

    return {
        "pool_type": type(pool).__name__,
        "size": _safe_int("size"),
        "checked_in": _safe_int("checkedin"),
        "checked_out": _safe_int("checkedout"),
        "overflow": _safe_int("overflow"),
    }


def collect_server_metrics(engine: Any = None) -> dict[str, Any]:
    """Collect host/container runtime, CPU, RAM, disk and DB pool metrics (zero PII)."""
    load_avg: dict[str, float] | None = None
    if hasattr(os, "getloadavg"):
        try:
            l1, l5, l15 = os.getloadavg()
            load_avg = {"1m": round(l1, 2), "5m": round(l5, 2), "15m": round(l15, 2)}
        except OSError:
            load_avg = None

    proc_times = os.times()
    process_cpu_seconds = round(float(proc_times.user + proc_times.system), 2)

    return {
        "hostname": socket.gethostname(),
        "os": f"{platform.system()} {platform.release()}",
        "architecture": platform.machine(),
        "python_version": sys.version.split()[0],
        "pid": os.getpid(),
        "cpu_count": os.cpu_count() or 1,
        "cpu_percent": _read_linux_cpu_percent(),
        "process_cpu_seconds": process_cpu_seconds,
        "load_avg": load_avg,
        "active_threads": threading.active_count(),
        "memory": _read_linux_memory_info(),
        "disk": _read_disk_usage(),
        "db_pool": _read_db_pool_metrics(engine),
    }


class TelemetryStore:
    """Thread-safe technical telemetry store (zero patient PII / zero clinical data)."""

    def __init__(
        self,
        *,
        max_events: int = 200,
        max_latency_samples: int = 1000,
        max_tracked_endpoints: int = 100,
        max_llm_series: int = 30,
    ) -> None:
        self._lock = Lock()
        self._started_at = datetime.now(timezone.utc)
        self._max_events = max_events
        self._max_latency_samples = max_latency_samples
        self._max_tracked_endpoints = max_tracked_endpoints
        self._max_llm_series = max_llm_series
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._started_at = datetime.now(timezone.utc)
            self._total_requests = 0
            self._status_codes: Counter[str] = Counter()
            self._status_classes: Counter[str] = Counter()
            self._latencies_ms: deque[float] = deque(maxlen=self._max_latency_samples)
            self._request_timestamps: deque[float] = deque()
            self._endpoint_stats: dict[str, dict[str, Any]] = {}
            self._recent_events: deque[dict[str, Any]] = deque(maxlen=self._max_events)
            self._llm_calls = 0
            self._llm_errors = 0
            self._llm_guardrail_blocks = 0
            self._llm_fallbacks = 0
            self._llm_prompt_tokens = 0
            self._llm_completion_tokens = 0
            self._llm_latencies_ms: deque[float] = deque(maxlen=self._max_latency_samples)
            self._llm_by_provider: Counter[str] = Counter()
            self._llm_by_model: dict[str, dict[str, int]] = {}
            self._llm_recent_calls: deque[dict[str, Any]] = deque(maxlen=self._max_llm_series)

    def _prune_rpm_locked(self, now_mono: float) -> None:
        cutoff = now_mono - 60.0
        while self._request_timestamps and self._request_timestamps[0] < cutoff:
            self._request_timestamps.popleft()

    def record_http_request(
        self,
        *,
        request_id: str,
        method: str,
        path: str,
        status_code: int,
        latency_ms: float,
        payload_sanitized: Any = None,
    ) -> None:
        status_class = f"{status_code // 100}xx"
        rounded_latency = round(latency_ms, 2)
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "http.request",
            "request_id": request_id,
            "http": {
                "method": method,
                "path": path,
                "status_code": status_code,
                "latency_ms": rounded_latency,
            },
        }
        if payload_sanitized is not None:
            event["payload"] = payload_sanitized

        now_mono = time.monotonic()
        endpoint_key = f"{method} {path}"

        with self._lock:
            self._total_requests += 1
            self._status_codes[str(status_code)] += 1
            self._status_classes[status_class] += 1
            self._latencies_ms.append(rounded_latency)
            self._request_timestamps.append(now_mono)
            self._prune_rpm_locked(now_mono)

            ep = self._endpoint_stats.get(endpoint_key)
            if ep is None and len(self._endpoint_stats) < self._max_tracked_endpoints:
                ep = {
                    "method": method,
                    "path": path,
                    "count": 0,
                    "error_count": 0,
                    "total_latency_ms": 0.0,
                    "max_latency_ms": 0.0,
                }
                self._endpoint_stats[endpoint_key] = ep
            if ep is not None:
                ep["count"] += 1
                if status_code >= 400:
                    ep["error_count"] += 1
                ep["total_latency_ms"] += rounded_latency
                if rounded_latency > ep["max_latency_ms"]:
                    ep["max_latency_ms"] = rounded_latency

            self._recent_events.appendleft(event)

    def record_llm_call(self, ai_usage: dict[str, Any], *, request_id: str) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        event = {
            "timestamp": now_iso,
            "event": "llm.inference",
            "request_id": request_id,
            "ai_usage": ai_usage,
        }
        prompt_tokens = int(ai_usage.get("prompt_tokens", 0))
        completion_tokens = int(ai_usage.get("completion_tokens", 0))
        total_tokens = prompt_tokens + completion_tokens
        provider = str(ai_usage.get("provider", "unknown"))
        model = str(ai_usage.get("model", "unknown"))
        latency_ms = round(float(ai_usage.get("latency_ms", 0.0)), 2)

        with self._lock:
            self._llm_calls += 1
            if ai_usage.get("status") != "ok":
                self._llm_errors += 1
            if ai_usage.get("guardrail_triggered"):
                self._llm_guardrail_blocks += 1
            if ai_usage.get("fallback_triggered"):
                self._llm_fallbacks += 1
            self._llm_prompt_tokens += prompt_tokens
            self._llm_completion_tokens += completion_tokens
            self._llm_latencies_ms.append(latency_ms)
            self._llm_by_provider[provider] += 1

            model_stats = self._llm_by_model.setdefault(
                model,
                {
                    "calls": 0,
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                },
            )
            model_stats["calls"] += 1
            model_stats["prompt_tokens"] += prompt_tokens
            model_stats["completion_tokens"] += completion_tokens
            model_stats["total_tokens"] += total_tokens

            self._llm_recent_calls.append(
                {
                    "timestamp": now_iso,
                    "provider": provider,
                    "model": model,
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": total_tokens,
                    "latency_ms": latency_ms,
                    "status": str(ai_usage.get("status", "unknown")),
                    "guardrail_triggered": bool(ai_usage.get("guardrail_triggered", False)),
                    "fallback_triggered": bool(ai_usage.get("fallback_triggered", False)),
                }
            )
            self._recent_events.appendleft(event)

    @staticmethod
    def _latency_summary(samples: list[float]) -> dict[str, float]:
        if not samples:
            return {"avg_ms": 0.0, "min_ms": 0.0, "max_ms": 0.0, "p95_ms": 0.0}
        ordered = sorted(samples)
        p95_idx = max(0, min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1))
        return {
            "avg_ms": round(sum(ordered) / len(ordered), 2),
            "min_ms": round(ordered[0], 2),
            "max_ms": round(ordered[-1], 2),
            "p95_ms": round(ordered[p95_idx], 2),
        }

    def snapshot_metrics(self) -> dict[str, Any]:
        with self._lock:
            now = datetime.now(timezone.utc)
            uptime_seconds = round((now - self._started_at).total_seconds(), 2)
            self._prune_rpm_locked(time.monotonic())

            error_requests = self._status_classes.get("4xx", 0) + self._status_classes.get("5xx", 0)
            rate_limited_requests = self._status_codes.get("429", 0)
            total_tokens = self._llm_prompt_tokens + self._llm_completion_tokens
            avg_tokens_per_call = round(total_tokens / self._llm_calls, 1) if self._llm_calls > 0 else 0.0

            top_endpoints = sorted(
                self._endpoint_stats.values(),
                key=lambda item: item["count"],
                reverse=True,
            )[:10]
            top_endpoints_serialized = [
                {
                    "method": ep["method"],
                    "path": ep["path"],
                    "count": ep["count"],
                    "error_count": ep["error_count"],
                    "avg_latency_ms": round(ep["total_latency_ms"] / ep["count"], 2) if ep["count"] else 0.0,
                    "max_latency_ms": round(ep["max_latency_ms"], 2),
                }
                for ep in top_endpoints
            ]

            return {
                "started_at": self._started_at.isoformat(),
                "uptime_seconds": uptime_seconds,
                "http": {
                    "total_requests": self._total_requests,
                    "error_requests": error_requests,
                    "rate_limited_requests": rate_limited_requests,
                    "requests_per_minute": len(self._request_timestamps),
                    "status_classes": dict(self._status_classes),
                    "status_codes": dict(self._status_codes),
                    "latency": self._latency_summary(list(self._latencies_ms)),
                    "top_endpoints": top_endpoints_serialized,
                },
                "llm": {
                    "total_calls": self._llm_calls,
                    "error_calls": self._llm_errors,
                    "guardrail_blocks": self._llm_guardrail_blocks,
                    "fallback_triggers": self._llm_fallbacks,
                    "prompt_tokens": self._llm_prompt_tokens,
                    "completion_tokens": self._llm_completion_tokens,
                    "total_tokens": total_tokens,
                    "avg_tokens_per_call": avg_tokens_per_call,
                    "by_provider": dict(self._llm_by_provider),
                    "by_model": {k: dict(v) for k, v in self._llm_by_model.items()},
                    "recent_calls": list(self._llm_recent_calls),
                    "latency": self._latency_summary(list(self._llm_latencies_ms)),
                },
            }

    def recent_events(self, *, limit: int = 50) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, self._max_events))
        with self._lock:
            return list(self._recent_events)[:safe_limit]


telemetry_store = TelemetryStore()
