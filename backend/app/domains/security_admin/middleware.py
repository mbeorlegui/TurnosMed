"""Defense-in-depth ASGI middleware enforcing CA-03 (ADMIN blocked 403 on all operational/clinical prefixes)."""

import json
import logging
from uuid import UUID

import jwt
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.domains.security_admin.models import UsuarioInterno
from app.domains.security_admin.service import record_audit_event

# Operational & clinical URL prefixes strictly forbidden to ADMIN (Design.md §2 & CA-03).
ADMIN_FORBIDDEN_PREFIXES: tuple[str, ...] = (
    "/api/v1/patients",
    "/api/v1/pacientes",
    "/api/v1/agenda",
    "/api/v1/appointments",
    "/api/v1/turnos",
    "/api/v1/waiting-room",
    "/api/v1/handoff",
    "/api/v1/whatsapp",
    "/api/v1/clinical",
    "/api/v1/hce",
    "/api/v1/scheduling",
    "/api/v1/public/appointments",
    "/api/v1/public/availability",
)
# Public architecture health probes remain exempt from auth/role segregation.
STATUS_EXEMPT_PATHS: frozenset[str] = frozenset(
    {
        "/api/v1/security/status",
        "/api/v1/scheduling/status",
        "/api/v1/clinical/status",
    }
)


class AdminSegregationMiddleware:
    """Guarantees CA-03 at middleware layer: ADMIN tokens receive 403 Forbidden on patient/agenda/WA/HCE paths."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.logger = logging.getLogger("turnosmed.segregation")

    @staticmethod
    def _extract_bearer(scope: Scope) -> str | None:
        for h_name, h_val in scope.get("headers", []):
            if h_name.lower() == b"authorization":
                raw = h_val.decode("latin-1")
                if raw.lower().startswith("bearer "):
                    return raw[7:].strip()
        return None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path: str = scope.get("path", "/")
        if path in STATUS_EXEMPT_PATHS or not path.startswith(ADMIN_FORBIDDEN_PREFIXES):
            await self.app(scope, receive, send)
            return

        token = self._extract_bearer(scope)
        if not token:
            await self.app(scope, receive, send)
            return

        settings = get_settings()
        try:
            payload = jwt.decode(
                token,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm],
                options={"verify_exp": True},
            )
        except jwt.PyJWTError:
            await self.app(scope, receive, send)
            return

        if payload.get("typ") == "access":
            user_uuid: UUID | None = None
            try:
                user_uuid = UUID(str(payload.get("sub")))
            except ValueError:
                user_uuid = None

            is_admin = payload.get("rol") == "ADMIN"
            if user_uuid is not None:
                try:
                    with SessionLocal() as db_check:
                        db_user = db_check.get(UsuarioInterno, user_uuid)
                        if db_user is not None:
                            is_admin = db_user.rol == "ADMIN"
                except Exception:
                    pass

            if is_admin:
                method = scope.get("method", "GET")
                try:
                    with SessionLocal() as db:
                        record_audit_event(
                            db,
                            accion="INTENTO_403",
                            id_usuario=user_uuid,
                            metadata={
                                "rol": "ADMIN",
                                "path": path,
                                "method": method,
                                "reason": "CA-03 segregation middleware block",
                            },
                        )
                except Exception:
                    self.logger.warning("Could not persist CA-03 audit event", exc_info=True)

                body = json.dumps(
                    {
                        "detail": (
                            "CA-03: Acceso denegado (403 Forbidden). El rol Administrador es estrictamente "
                            "técnico y no tiene acceso a pacientes, agenda, sala de espera, handoff WA ni HCE."
                        )
                    }
                ).encode("utf-8")
                await send(
                    {
                        "type": "http.response.start",
                        "status": 403,
                        "headers": [(b"content-type", b"application/json")],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                return

        await self.app(scope, receive, send)
