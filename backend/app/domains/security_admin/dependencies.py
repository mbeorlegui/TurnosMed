"""FastAPI RBAC + ABAC dependencies enforcing Design.md §10.1, CA-03, RF-08 and RN-07."""

from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domains.security_admin.crypto import ARGENTINA_TZ, decode_jwt_token
from app.domains.security_admin.models import AuditoriaAccesoHCE, UsuarioInterno
from app.domains.security_admin.service import (
    _is_password_expired,
    get_or_create_parameters,
    record_audit_event,
)

_REVOCATION_ACTIONS: tuple[str, ...] = (
    "LOGOUT",
    "SESION_EXPIRADA_TIMEOUT",
    "CAMBIO_PASSWORD_EXITOSO",
)


def _check_token_not_revoked(db: Session, user_id: UUID, payload: dict[str, object]) -> None:
    """BUG-22: Reject JWTs issued prior to the user's latest logout, inactivity timeout, or password change."""
    raw_iat = payload.get("iat_ts", payload.get("iat"))
    if not isinstance(raw_iat, (int, float)):
        return
    last_rev = db.scalar(
        select(AuditoriaAccesoHCE)
        .where(
            AuditoriaAccesoHCE.id_usuario == user_id,
            AuditoriaAccesoHCE.accion.in_(_REVOCATION_ACTIONS),
        )
        .order_by(desc(AuditoriaAccesoHCE.fecha_hora))
        .limit(1)
    )
    if last_rev is None:
        return
    rev_dt = last_rev.fecha_hora
    if rev_dt.tzinfo is None:
        rev_dt = rev_dt.replace(tzinfo=timezone.utc)
    if float(raw_iat) < rev_dt.timestamp():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token revocado por cierre de sesión o cambio de contraseña. Iniciá sesión nuevamente.",
            headers={"WWW-Authenticate": "Bearer", "X-Session-Expired-Reason": "token_revoked"},
        )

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

    _check_token_not_revoked(db, user.id_usuario, payload)

    params = get_or_create_parameters(db)
    now_utc = datetime.now(timezone.utc)

    # BUG-27: Enforce daily 2FA rollover past midnight (00:00 AR) and live password expiration
    today_ar = now_utc.astimezone(ARGENTINA_TZ).date()
    if user.fecha_ultimo_2fa_exitoso != today_ar:
        user.ultima_actividad = None
        db.add(user)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Nuevo día calendario: se requiere verificación 2FA diaria (RF-08).",
            headers={"X-Session-Expired-Reason": "daily_2fa_required"},
        )

    if _is_password_expired(user, params, now_utc):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tu contraseña venció según la política del consultorio. Renovela para continuar.",
            headers={"X-Session-Expired-Reason": "password_expired"},
        )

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


def require_hce_write_for_timeout_autosave(
    request: Request, credentials: OptionalBearer, db: DbSession
) -> UsuarioInterno:
    """CA-04 / H-01: Allow MEDICO autosave right before or within a 5-min grace window after 30m inactivity timeout."""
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

    if user.rol != "MEDICO" or not user.numero_matricula:
        _deny_403(
            db,
            user,
            request,
            reason="Escritura en Historia Clínica Electrónica reservada exclusivamente a profesionales MEDICO con matrícula.",
        )

    params = get_or_create_parameters(db)
    now_utc = datetime.now(timezone.utc)
    if user.ultima_actividad is not None:
        last_act = user.ultima_actividad
        if last_act.tzinfo is None:
            last_act = last_act.replace(tzinfo=timezone.utc)
        idle_seconds = (now_utc - last_act).total_seconds()
        if idle_seconds >= (params.timeout_inactividad_min * 60) + 300:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Sesión expirada fuera de la ventana de autoguardado.",
                headers={"X-Session-Expired-Reason": "inactivity_timeout"},
            )
        return user

    # If session-status just flipped ultima_actividad=None due to 30m timeout, allow a 120s grace window.
    last_session_event = db.scalar(
        select(AuditoriaAccesoHCE)
        .where(
            AuditoriaAccesoHCE.id_usuario == user.id_usuario,
            AuditoriaAccesoHCE.accion.in_(("LOGOUT", "SESION_EXPIRADA_TIMEOUT")),
        )
        .order_by(desc(AuditoriaAccesoHCE.fecha_hora))
        .limit(1)
    )
    if last_session_event is not None and last_session_event.accion == "SESION_EXPIRADA_TIMEOUT":
        ev_time = last_session_event.fecha_hora
        if ev_time.tzinfo is None:
            ev_time = ev_time.replace(tzinfo=timezone.utc)
        if now_utc - ev_time <= timedelta(seconds=120):
            return user

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sesión cerrada. Iniciá sesión nuevamente.",
        headers={"X-Session-Expired-Reason": "logged_out"},
    )


AdminUser = Annotated[UsuarioInterno, Depends(require_admin)]
OperationalAgendaUser = Annotated[UsuarioInterno, Depends(require_operational_agenda_access)]
HandoffUser = Annotated[UsuarioInterno, Depends(require_handoff_access)]
HCEReadUser = Annotated[UsuarioInterno, Depends(require_hce_read)]
HCEWriteUser = Annotated[UsuarioInterno, Depends(require_hce_write)]
HCEAutosaveTimeoutUser = Annotated[UsuarioInterno, Depends(require_hce_write_for_timeout_autosave)]
