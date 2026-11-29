import json
import logging
import time
from typing import Any
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import request_id_ctx, sanitize_payload
from app.core.telemetry import telemetry_store

MAX_LOGGABLE_JSON_BYTES = 8192


class StructuredLoggingMiddleware:
    """Pure ASGI middleware emitting sanitized structured JSON logs with latency (ms) and request IDs."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.logger = logging.getLogger("turnosmed.http")

    @staticmethod
    def _extract_header(scope: Scope, name: bytes) -> str | None:
        for header_name, header_value in scope.get("headers", []):
            if header_name.lower() == name:
                return header_value.decode("latin-1")
        return None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method: str = scope.get("method", "GET")
        path: str = scope.get("path", "/")
        client = scope.get("client")
        client_ip = client[0] if client else "unknown"

        incoming_request_id = self._extract_header(scope, b"x-request-id")
        request_id = (incoming_request_id or str(uuid4()))[:64]
        ctx_token = request_id_ctx.set(request_id)

        content_type = (self._extract_header(scope, b"content-type") or "").lower()
        content_length_raw = self._extract_header(scope, b"content-length")
        content_length = int(content_length_raw) if (content_length_raw and content_length_raw.isdigit()) else None

        should_capture_json = (
            method in ("POST", "PUT", "PATCH")
            and "application/json" in content_type
            and (content_length is None or content_length <= MAX_LOGGABLE_JSON_BYTES)
        )

        sanitized_payload: Any = None
        downstream_receive = receive

        if should_capture_json:
            body_chunks: list[bytes] = []
            total_bytes = 0
            exceeded_limit = False

            while True:
                message = await receive()
                if message["type"] == "http.request":
                    chunk = message.get("body", b"")
                    if chunk:
                        total_bytes += len(chunk)
                        body_chunks.append(chunk)
                        if total_bytes > MAX_LOGGABLE_JSON_BYTES:
                            exceeded_limit = True
                    if not message.get("more_body", False):
                        break
                elif message["type"] == "http.disconnect":
                    break

            raw_body = b"".join(body_chunks)
            if exceeded_limit:
                sanitized_payload = {"_note": f"json_body_exceeded_{MAX_LOGGABLE_JSON_BYTES}_bytes"}
            elif raw_body:
                try:
                    parsed = json.loads(raw_body.decode("utf-8"))
                    sanitized_payload = sanitize_payload(parsed)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    sanitized_payload = {"_note": "invalid_json_payload"}

            body_sent = False

            async def replay_receive() -> Message:
                nonlocal body_sent
                if not body_sent:
                    body_sent = True
                    return {"type": "http.request", "body": raw_body, "more_body": False}
                return {"type": "http.disconnect"}

            downstream_receive = replay_receive

        started = time.perf_counter()
        status_code = 500

        async def send_with_headers(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", request_id.encode("latin-1")))
                headers.append((b"x-response-time-ms", f"{elapsed_ms:.2f}".encode("latin-1")))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, downstream_receive, send_with_headers)
        except Exception:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            self.logger.exception(
                "Unhandled HTTP exception",
                extra={
                    "event": "http.error",
                    "request_id": request_id,
                    "http": {
                        "method": method,
                        "path": path,
                        "status_code": 500,
                        "latency_ms": elapsed_ms,
                        "client_ip": client_ip,
                    },
                    "payload": sanitized_payload,
                },
            )
            telemetry_store.record_http_request(
                request_id=request_id,
                method=method,
                path=path,
                status_code=500,
                latency_ms=elapsed_ms,
                payload_sanitized=sanitized_payload,
            )
            raise
        else:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            log_extra: dict[str, Any] = {
                "event": "http.request",
                "request_id": request_id,
                "http": {
                    "method": method,
                    "path": path,
                    "status_code": status_code,
                    "latency_ms": elapsed_ms,
                    "client_ip": client_ip,
                },
            }
            if sanitized_payload is not None:
                log_extra["payload"] = sanitized_payload

            self.logger.info("HTTP request completed", extra=log_extra)
            telemetry_store.record_http_request(
                request_id=request_id,
                method=method,
                path=path,
                status_code=status_code,
                latency_ms=elapsed_ms,
                payload_sanitized=sanitized_payload,
            )
        finally:
            request_id_ctx.reset(ctx_token)
