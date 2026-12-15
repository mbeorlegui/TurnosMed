from contextvars import ContextVar
from datetime import datetime, timezone
import json
import logging
import re
import sys
from typing import Any

from app.core.config import get_settings

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")

_UUID_PATH_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
_LONG_DIGITS_PATH_RE = re.compile(r"(?<=/)\d{6,}(?=/|$)")

# Strict Ley 25.326 + OWASP API3 redaction catalog.
# Any key matching or containing these tokens is redacted before logging or telemetry storage.
SENSITIVE_KEY_EXACT: frozenset[str] = frozenset(
    {
        "dni",
        "email",
        "phone",
        "telefono",
        "telefono_whatsapp",
        "nombre",
        "apellido",
        "nombre_completo",
        "nro_afiliado",
        "obra_social_prepaga",
        "alergeno",
        "reaccion_observada",
        "evolucion_texto",
        "motivo_consulta",
        "principio_activo_o_nombre",
        "dosis_frecuencia",
        "descripcion",
        "observaciones",
        "resumen_contexto",
        "otp",
        "totp",
        "codigo_2fa",
        "code",
        "mensaje",
        "message",
        "motivo",
        "motivo_cancelacion",
        "nota_resolucion",
        "severidad",
        "categoria",
        "fecha_aproximada",
        "fecha_inicio",
        "from",
        "wa_id",
        "name",
        "text",
        "body",
        "contacts",
        "messages",
        "profile",
        "q",
    }
)

SENSITIVE_KEY_SUBSTRINGS: tuple[str, ...] = (
    "password",
    "passwd",
    "pwd",
    "secret",
    "token",
    "authorization",
    "api_key",
    "apikey",
    "recovery_key",
    "master_key",
    "private_key",
    "hash",
    "cookie",
    "credential",
    "alergi",
    "antecedent",
    "medicacion",
    "evolucion",
    "historia_clinica",
    "paciente",
)

REDACTED_VALUE = "[REDACTED]"
MAX_STRING_LENGTH = 256
MAX_COLLECTION_ITEMS = 25
MAX_DEPTH = 5


def sanitize_path_for_telemetry(path: str) -> str:
    """Replace UUIDs and long numeric IDs/DNIs in URL paths so telemetry/audit cannot correlate patients (CA-03)."""
    cleaned = _UUID_PATH_RE.sub("{id}", path or "/")
    cleaned = _LONG_DIGITS_PATH_RE.sub("{redacted}", cleaned)
    return cleaned


def _is_sensitive_key(key: str) -> bool:
    normalized = key.strip().lower()
    if normalized in SENSITIVE_KEY_EXACT:
        return True
    return any(fragment in normalized for fragment in SENSITIVE_KEY_SUBSTRINGS)


def sanitize_payload(value: Any, *, _depth: int = 0) -> Any:
    """Recursively sanitize arbitrary JSON-like payloads removing secrets, PII, and clinical data."""
    if _depth >= MAX_DEPTH:
        return "[MAX_DEPTH_TRUNCATED]"

    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for idx, (key, item) in enumerate(value.items()):
            if idx >= MAX_COLLECTION_ITEMS:
                sanitized["_truncated_keys"] = len(value) - MAX_COLLECTION_ITEMS
                break
            key_str = str(key)
            if _is_sensitive_key(key_str):
                sanitized[key_str] = REDACTED_VALUE
            else:
                sanitized[key_str] = sanitize_payload(item, _depth=_depth + 1)
        return sanitized

    if isinstance(value, (list, tuple)):
        sliced = list(value[:MAX_COLLECTION_ITEMS])
        result = [sanitize_payload(item, _depth=_depth + 1) for item in sliced]
        if len(value) > MAX_COLLECTION_ITEMS:
            result.append(f"[+{len(value) - MAX_COLLECTION_ITEMS} items truncated]")
        return result

    if isinstance(value, str):
        if len(value) > MAX_STRING_LENGTH:
            return f"{value[:MAX_STRING_LENGTH]}...[truncated:{len(value)}chars]"
        return value

    if isinstance(value, (int, float, bool)) or value is None:
        return value

    return str(value)[:MAX_STRING_LENGTH]


class StructuredJsonFormatter(logging.Formatter):
    """One-line JSON formatter capturing HTTP status, latency (ms), sanitized payload, and AI tokens."""

    def __init__(self, *, service: str, environment: str) -> None:
        super().__init__()
        self.service = service
        self.environment = environment

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": self.service,
            "environment": self.environment,
            "logger": record.name,
            "event": getattr(record, "event", "app.log"),
            "request_id": getattr(record, "request_id", None) or request_id_ctx.get(),
            "message": record.getMessage(),
        }

        for extra_field in ("http", "payload", "ai_usage", "security", "context"):
            field_val = getattr(record, extra_field, None)
            if field_val is not None:
                log_entry[extra_field] = (
                    sanitize_payload(field_val)
                    if extra_field in ("payload", "context", "security")
                    else field_val
                )

        if record.exc_info:
            exc_type = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"
            detail = (
                "internal_error"
                if self.environment == "production"
                else str(record.exc_info[1])[:MAX_STRING_LENGTH]
            )
            log_entry["error"] = {
                "type": exc_type,
                "detail": detail,
            }

        return json.dumps(log_entry, ensure_ascii=False, default=str)


def configure_logging() -> logging.Logger:
    """Configure root and TurnosMed loggers for structured JSON stdout output."""
    settings = get_settings()
    level = getattr(logging, settings.log_level, logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        StructuredJsonFormatter(
            service=f"{settings.app_name.lower()}-backend",
            environment=settings.app_env,
        )
    )

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(level)
    root_logger.addHandler(handler)

    # Keep uvicorn access logs quiet because our ASGI middleware logs richer structured JSON.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)

    return logging.getLogger("turnosmed")


def log_llm_usage(
    *,
    provider: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: float,
    status: str = "ok",
    http_status: int = 200,
    guardrail_triggered: bool = False,
    fallback_triggered: bool = False,
) -> dict[str, Any]:
    """Emit a structured JSON log and update technical telemetry for an LLM inference call."""
    from app.core.telemetry import telemetry_store

    total_tokens = prompt_tokens + completion_tokens
    ai_usage = {
        "provider": provider,
        "model": model,
        "http_status": http_status,
        "status": status,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "latency_ms": round(latency_ms, 2),
        "guardrail_triggered": guardrail_triggered,
        "fallback_triggered": fallback_triggered,
    }

    logger = logging.getLogger("turnosmed.llm")
    logger.info(
        "LLM inference processed",
        extra={
            "event": "llm.inference",
            "request_id": request_id_ctx.get(),
            "ai_usage": ai_usage,
        },
    )

    telemetry_store.record_llm_call(ai_usage, request_id=request_id_ctx.get())
    return ai_usage
