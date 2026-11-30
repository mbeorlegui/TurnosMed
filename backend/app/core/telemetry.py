from collections import Counter, deque
from datetime import datetime, timezone
import math
from threading import Lock
from typing import Any


class TelemetryStore:
    """Thread-safe technical telemetry store (zero patient PII / zero clinical data)."""

    def __init__(self, *, max_events: int = 200, max_latency_samples: int = 1000) -> None:
        self._lock = Lock()
        self._started_at = datetime.now(timezone.utc)
        self._max_events = max_events
        self._max_latency_samples = max_latency_samples
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._started_at = datetime.now(timezone.utc)
            self._total_requests = 0
            self._status_codes: Counter[str] = Counter()
            self._status_classes: Counter[str] = Counter()
            self._latencies_ms: deque[float] = deque(maxlen=self._max_latency_samples)
            self._recent_events: deque[dict[str, Any]] = deque(maxlen=self._max_events)
            self._llm_calls = 0
            self._llm_errors = 0
            self._llm_guardrail_blocks = 0
            self._llm_fallbacks = 0
            self._llm_prompt_tokens = 0
            self._llm_completion_tokens = 0
            self._llm_latencies_ms: deque[float] = deque(maxlen=self._max_latency_samples)
            self._llm_by_provider: Counter[str] = Counter()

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
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "http.request",
            "request_id": request_id,
            "http": {
                "method": method,
                "path": path,
                "status_code": status_code,
                "latency_ms": round(latency_ms, 2),
            },
        }
        if payload_sanitized is not None:
            event["payload"] = payload_sanitized

        with self._lock:
            self._total_requests += 1
            self._status_codes[str(status_code)] += 1
            self._status_classes[status_class] += 1
            self._latencies_ms.append(round(latency_ms, 2))
            self._recent_events.appendleft(event)

    def record_llm_call(self, ai_usage: dict[str, Any], *, request_id: str) -> None:
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "llm.inference",
            "request_id": request_id,
            "ai_usage": ai_usage,
        }
        with self._lock:
            self._llm_calls += 1
            if ai_usage.get("status") != "ok":
                self._llm_errors += 1
            if ai_usage.get("guardrail_triggered"):
                self._llm_guardrail_blocks += 1
            if ai_usage.get("fallback_triggered"):
                self._llm_fallbacks += 1
            self._llm_prompt_tokens += int(ai_usage.get("prompt_tokens", 0))
            self._llm_completion_tokens += int(ai_usage.get("completion_tokens", 0))
            self._llm_latencies_ms.append(float(ai_usage.get("latency_ms", 0.0)))
            self._llm_by_provider[str(ai_usage.get("provider", "unknown"))] += 1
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
            return {
                "started_at": self._started_at.isoformat(),
                "uptime_seconds": uptime_seconds,
                "http": {
                    "total_requests": self._total_requests,
                    "status_classes": dict(self._status_classes),
                    "status_codes": dict(self._status_codes),
                    "latency": self._latency_summary(list(self._latencies_ms)),
                },
                "llm": {
                    "total_calls": self._llm_calls,
                    "error_calls": self._llm_errors,
                    "guardrail_blocks": self._llm_guardrail_blocks,
                    "fallback_triggers": self._llm_fallbacks,
                    "prompt_tokens": self._llm_prompt_tokens,
                    "completion_tokens": self._llm_completion_tokens,
                    "total_tokens": self._llm_prompt_tokens + self._llm_completion_tokens,
                    "by_provider": dict(self._llm_by_provider),
                    "latency": self._latency_summary(list(self._llm_latencies_ms)),
                },
            }

    def recent_events(self, *, limit: int = 50) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, self._max_events))
        with self._lock:
            return list(self._recent_events)[:safe_limit]


telemetry_store = TelemetryStore()
