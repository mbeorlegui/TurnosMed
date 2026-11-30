"""FastAPI RBAC + ABAC dependencies enforcing Design.md §10.1, CA-03, RF-08 and RN-07."""

from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domains.security_admin.crypto import decode_jwt_token
from app.domains.security_admin.models import UsuarioInterno
from app.domains.security_admin.service import get_or_create_parameters, record_audit_event

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]
OptionalBearer = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]


def _resolve_authenticated_user(
    credentials: HTTPAuthorizationCredentials | None,
    db: Session,
    *,
    touch_activity: bool,
) -> UsuarioInterno:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticación requerida.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_jwt_token(credentials.credentials, expected_type="access")
        user_id = UUID(str(payload["sub"]))
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.get(UsuarioInterno, user_id)
    if user is None or not user.activo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario inactivo o inexistente.",
        )

    if user.ultima_actividad is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesión cerrada. Iniciá sesión nuevamente.",
            headers={"X-Session-Expired-Reason": "logged_out"},
        )

    params = get_or_create_parameters(db)
    now_utc = datetime.now(timezone.utc)
    last_act = user.ultima_actividad
    if last_act.tzinfo is None:
        last_act = last_act.replace(tzinfo=timezone.utc)

    idle_seconds = (now_utc - last_act).total_seconds()
    timeout_seconds = params.timeout_inactividad_min * 60
    if idle_seconds >= timeout_seconds:
        user.ultima_actividad = None
        db.add(user)
        record_audit_event(
            db,
            accion="SESION_EXPIRADA_TIMEOUT",
            id_usuario=user.id_usuario,
            metadata={"rol": user.rol, "timeout_minutes": params.timeout_inactividad_min},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Sesión expirada por inactividad ({params.timeout_inactividad_min} minutos).",
            headers={"X-Session-Expired-Reason": "inactivity_timeout"},
        )

    if touch_activity:
        user.ultima_actividad = now_utc
        db.add(user)
        db.commit()
        db.refresh(user)

    return user


def get_current_user(credentials: OptionalBearer, db: DbSession) -> UsuarioInterno:
    """Validate Bearer JWT, enforce 30m inactivity timeout, and renew ultima_actividad."""
    return _resolve_authenticated_user(credentials, db, touch_activity=True)


def get_current_user_passive(credentials: OptionalBearer, db: DbSession) -> UsuarioInterno:
    """Validate Bearer JWT and 30m timeout WITHOUT renewing ultima_actividad (for session-status polling)."""
    return _resolve_authenticated_user(credentials, db, touch_activity=False)


CurrentUser = Annotated[UsuarioInterno, Depends(get_current_user)]
PassiveUser = Annotated[UsuarioInterno, Depends(get_current_user_passive)]


def _deny_403(db: Session, user: UsuarioInterno, request: Request, *, reason: str) -> None:
    record_audit_event(
        db,
        accion="INTENTO_403",
        id_usuario=user.id_usuario,
        metadata={
            "rol": user.rol,
            "path": request.url.path,
            "method": request.method,
            "reason": reason,
        },
    )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=reason,
    )


def require_admin(request: Request, user: CurrentUser, db: DbSession) -> UsuarioInterno:
    """Exclusive access for technical ADMIN role."""
    if user.rol != "ADMIN":
        _deny_403(db, user, request, reason="Acceso exclusivo para el rol Administrador.")
    return user


def require_operational_agenda_access(request: Request, user: CurrentUser, db: DbSession) -> UsuarioInterno:
    """Allow RECEPCIONISTA and MEDICO on agenda/patients/waiting-room; block ADMIN (CA-03)."""
    if user.rol not in ("RECEPCIONISTA", "MEDICO"):
        _deny_403(
            db,
            user,
            request,
            reason="CA-03: Segregación de funciones — el rol Administrador no puede acceder a pacientes ni agenda operativa.",
        )
    return user


def require_handoff_access(request: Request, user: CurrentUser, db: DbSession) -> UsuarioInterno:
    """Allow ONLY RECEPCIONISTA on WhatsApp Handoff inbox (Design.md §2 & §10.1)."""
    if user.rol != "RECEPCIONISTA":
        _deny_403(
            db,
            user,
            request,
            reason="La Bandeja de Derivaciones de WhatsApp es exclusiva de Recepción.",
        )
    return user


def require_hce_read(request: Request, user: CurrentUser, db: DbSession) -> UsuarioInterno:
    """Allow HCE read ONLY for MEDICO (with matricula) or RECEPCIONISTA with ABAC permiso_hce_especial=true."""
    if user.rol == "MEDICO" and user.numero_matricula:
        return user
    if user.rol == "RECEPCIONISTA" and user.permiso_hce_especial:
        return user
    _deny_403(
        db,
        user,
        request,
        reason="Acceso denegado a Historia Clínica Electrónica (requiere rol MEDICO o permiso_hce_especial).",
    )
    return user  # pragma: no cover


def require_hce_write(request: Request, user: CurrentUser, db: DbSession) -> UsuarioInterno:
    """Allow HCE write EXCLUSIVELY for MEDICO with valid matricula (RN-07 / Design.md §10.1)."""
    if user.rol == "MEDICO" and user.numero_matricula:
        return user
    _deny_403(
        db,
        user,
        request,
        reason="Escritura en Historia Clínica Electrónica reservada exclusivamente a profesionales MEDICO con matrícula.",
    )
    return user  # pragma: no cover


AdminUser = Annotated[UsuarioInterno, Depends(require_admin)]
OperationalAgendaUser = Annotated[UsuarioInterno, Depends(require_operational_agenda_access)]
HandoffUser = Annotated[UsuarioInterno, Depends(require_handoff_access)]
HCEReadUser = Annotated[UsuarioInterno, Depends(require_hce_read)]
HCEWriteUser = Annotated[UsuarioInterno, Depends(require_hce_write)]
