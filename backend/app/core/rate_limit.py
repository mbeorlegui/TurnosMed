"""OWASP API4 (DoS / Quotas): Sliding-window rate limiter by client IP and authenticated user."""

from collections import deque
import json
import logging
from threading import Lock
import time

import jwt
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import get_settings

AUTH_STRICT_PATHS: frozenset[str] = frozenset(
    {
        "/api/v1/auth/login",
        "/api/v1/auth/2fa/verify",
        "/api/v1/auth/change-password",
    }
)
EXEMPT_PATHS: frozenset[str] = frozenset({"/api/health"})


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter (60s window)."""

    def __init__(self, window_seconds: int = 60, max_keys: int = 10_000) -> None:
        self._window = window_seconds
        self._max_keys = max_keys
        self._lock = Lock()
        self._buckets: dict[str, deque[float]] = {}

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def _prune_stale_locked(self, cutoff: float) -> None:
        stale_keys = [k for k, q in self._buckets.items() if not q or q[-1] <= cutoff]
        for k in stale_keys:
            del self._buckets[k]
        # Hard cap to prevent unbounded memory growth under spoofed-key floods
        while len(self._buckets) >= self._max_keys:
            oldest_key = next(iter(self._buckets))
            del self._buckets[oldest_key]

    def check(self, key: str, limit: int) -> tuple[bool, int, int]:
        """Return (allowed, remaining, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self._window
        with self._lock:
            if len(self._buckets) >= self._max_keys or len(self._buckets) > 1000:
                self._prune_stale_locked(cutoff)
            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                retry_after = max(1, int(self._window - (now - bucket[0])) + 1)
                return False, 0, retry_after

            bucket.append(now)
            remaining = max(0, limit - len(bucket))
            return True, remaining, 0


rate_limiter = SlidingWindowRateLimiter(window_seconds=60)


class RateLimitMiddleware:
    """Pure ASGI middleware enforcing per-IP, per-auth-endpoint, and per-authenticated-user quotas."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.logger = logging.getLogger("turnosmed.ratelimit")

    @staticmethod
    def _extract_header(scope: Scope, name: bytes) -> str | None:
        for h_name, h_val in scope.get("headers", []):
            if h_name.lower() == name:
                return h_val.decode("latin-1")
        return None

    def _client_ip(self, scope: Scope) -> str:
        settings = get_settings()
        if settings.trust_proxy_headers:
            forwarded = self._extract_header(scope, b"x-forwarded-for")
            if forwarded:
                parts = [p.strip() for p in forwarded.split(",") if p.strip()]
                if parts:
                    return parts[-1]
        client = scope.get("client")
        return client[0] if client else "unknown"

    def _authenticated_user_sub(self, scope: Scope) -> str | None:
        auth = self._extract_header(scope, b"authorization")
        if not auth or not auth.lower().startswith("bearer "):
            return None
        token = auth[7:].strip()
        if not token:
            return None
        settings = get_settings()
        try:
            payload = jwt.decode(
                token,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm],
                options={"verify_exp": True},
            )
            sub = payload.get("sub")
            return str(sub) if sub else None
        except jwt.PyJWTError:
            return None

    async def _send_429(self, send: Send, *, limit: int, retry_after: int, scope_key: str) -> None:
        body = json.dumps(
            {
                "detail": "Demasiadas solicitudes. Esperá unos segundos antes de reintentar (OWASP API4).",
                "retry_after_seconds": retry_after,
                "quota_scope": scope_key,
            }
        ).encode("utf-8")
        headers = [
            (b"content-type", b"application/json"),
            (b"retry-after", str(retry_after).encode("latin-1")),
            (b"x-ratelimit-limit", str(limit).encode("latin-1")),
            (b"x-ratelimit-remaining", b"0"),
        ]
        await send({"type": "http.response.start", "status": 429, "headers": headers})
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        settings = get_settings()
        path = scope.get("path", "/")
        if not settings.rate_limit_enabled or path in EXEMPT_PATHS:
            await self.app(scope, receive, send)
            return

        client_ip = self._client_ip(scope)

        # 1. Stricter quota on authentication endpoints to mitigate brute-force attacks.
        if path in AUTH_STRICT_PATHS:
            allowed, remaining, retry_after = rate_limiter.check(
                f"auth_ip:{client_ip}", settings.rate_limit_auth_per_minute
            )
            if not allowed:
                self.logger.warning(
                    "Auth rate limit exceeded",
                    extra={"event": "security.rate_limit", "security": {"scope": "auth_ip", "path": path}},
                )
                await self._send_429(
                    send,
                    limit=settings.rate_limit_auth_per_minute,
                    retry_after=retry_after,
                    scope_key="auth_ip",
                )
                return

        # 2. General per-IP quota.
        allowed, ip_remaining, retry_after = rate_limiter.check(
            f"ip:{client_ip}", settings.rate_limit_ip_per_minute
        )
        if not allowed:
            self.logger.warning(
                "IP rate limit exceeded",
                extra={"event": "security.rate_limit", "security": {"scope": "ip", "path": path}},
            )
            await self._send_429(
                send,
                limit=settings.rate_limit_ip_per_minute,
                retry_after=retry_after,
                scope_key="ip",
            )
            return

        active_limit = settings.rate_limit_ip_per_minute
        active_remaining = ip_remaining

        # 3. Per-authenticated-user quota (OWASP API4).
        user_sub = self._authenticated_user_sub(scope)
        if user_sub:
            allowed_u, user_remaining, retry_after_u = rate_limiter.check(
                f"user:{user_sub}", settings.rate_limit_user_per_minute
            )
            if not allowed_u:
                self.logger.warning(
                    "User rate limit exceeded",
                    extra={"event": "security.rate_limit", "security": {"scope": "user", "path": path}},
                )
                await self._send_429(
                    send,
                    limit=settings.rate_limit_user_per_minute,
                    retry_after=retry_after_u,
                    scope_key="user",
                )
                return
            active_limit = settings.rate_limit_user_per_minute
            active_remaining = user_remaining

        async def send_with_quota_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"x-ratelimit-limit", str(active_limit).encode("latin-1")))
                headers.append((b"x-ratelimit-remaining", str(active_remaining).encode("latin-1")))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_quota_headers)
