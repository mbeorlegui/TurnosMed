"""Business services for `security_admin` (Phase 3: Auth, Daily 2FA, Timeout 30m, RBAC/ABAC, Audit)."""

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
import jwt
from sqlalchemy import desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.privacy import sanitize_audit_metadata_for_admin
from app.domains.security_admin.crypto import (
    ARGENTINA_TZ,
    create_jwt_token,
    decode_jwt_token,
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_totp_secret,
    get_current_totp_code,
    get_totp_provisioning_uri,
    hash_password,
    validate_password_strength,
    verify_and_consume_totp_code,
    verify_password,
)
from app.domains.security_admin.models import (
    AuditoriaAccesoHCE,
    ParametroYBackup,
    UsuarioInterno,
    UsuarioPasswordHistorial,
)
from app.domains.security_admin.schemas import (
    AuditEntryAdminResponse,
    AuthFlowResponse,
    DomainStatusResponse,
    ParametrosUpdateRequest,
    SessionStatusResponse,
    UserCreateRequest,
    UserPublic,
    UserUpdateRequest,
)

# BUG-26: Per grill-me.md §1 P6, DEMO_MODE TOTP helper codes are exposed ONLY for seeded demo accounts.
SEED_DEMO_EMAILS: frozenset[str] = frozenset(
    {
        "admin@turnosmed.local",
        "dr.gomez@turnosmed.local",
        "dra.paz@turnosmed.local",
        "recepcion@turnosmed.local",
        "recepcion.hce@turnosmed.local",
    }
)

# Precomputed dummy Argon2id hash to equalize timing when login email does not exist (anti-enumeration).
_DUMMY_PASSWORD_HASH: str = hash_password("TurnosMed-Dummy-Timing-Guard-99!")


def get_domain_status() -> DomainStatusResponse:
    return DomainStatusResponse(
        domain="security_admin",
        status="active",
        phase_ready="Fase 7 (Seguridad, 2FA Diario, Timeout 30m, RBAC/ABAC, Auditoría Técnica y Backups Cifrados .tmbak Modos 1 y 2)",
        responsibilities=[
            "Autenticación Argon2id, 2FA TOTP diario y timeout 30m con aviso 28m (RF-08)",
            "Validación de matrícula médica obligatoria (RN-07)",
            "Middleware y dependencias RBAC + ABAC con segregación estricta de ADMIN (CA-03)",
            "Parámetros del consultorio, auditoría técnica sin PII, telemetría y Backups .tmbak (H-02 / H-04)",
        ],
        trust_boundary="Sin acceso a datos filiatorios de pacientes, agenda operativa ni HCE.",
    )


def record_audit_event(
    db: Session,
    *,
    accion: str,
    id_usuario: UUID | None = None,
    id_paciente: UUID | None = None,
    metadata: dict[str, Any] | None = None,
    commit: bool = True,
    fecha_hora: datetime | None = None,
) -> AuditoriaAccesoHCE:
    entry = AuditoriaAccesoHCE(
        id_usuario=id_usuario,
        id_paciente=id_paciente,
        accion=accion,
        metadata_json=metadata or {},
        fecha_hora=fecha_hora or datetime.now(timezone.utc),
    )
    db.add(entry)
    if commit:
        db.commit()
    else:
        db.flush()
    return entry


def get_or_create_parameters(db: Session) -> ParametroYBackup:
    params = db.get(ParametroYBackup, 1)
    if params is None:
        params = ParametroYBackup(id_parametro=1)
        db.add(params)
        db.commit()
        db.refresh(params)
    return params


def _is_password_expired(user: UsuarioInterno, params: ParametroYBackup, now_utc: datetime) -> bool:
    """Design.md §10.2.3: password expiration applies to MEDICO and RECEPCIONISTA."""
    if user.rol not in ("MEDICO", "RECEPCIONISTA"):
        return False
    last_change = user.fecha_ultimo_cambio_pwd
    if last_change.tzinfo is None:
        last_change = last_change.replace(tzinfo=timezone.utc)
    return (now_utc - last_change).days >= params.dias_vencimiento_password


def _warning_minutes(timeout_minutes: int) -> int:
    settings = get_settings()
    if timeout_minutes == settings.session_timeout_minutes:
        return settings.session_warning_minutes
    return max(1, timeout_minutes - 2)


def _issue_authenticated_response(
    db: Session,
    user: UsuarioInterno,
    params: ParametroYBackup,
    now_utc: datetime,
    *,
    audit_action: str,
    client_ip: str | None = None,
) -> AuthFlowResponse:
    if _is_password_expired(user, params, now_utc):
        pwd_token = create_jwt_token(
            user_id=user.id_usuario,
            rol=user.rol,
            permiso_hce_especial=user.permiso_hce_especial,
            token_type="password_change",
            expires_minutes=10,
        )
        record_audit_event(
            db,
            accion="PASSWORD_VENCIDA_FORZADA",
            id_usuario=user.id_usuario,
            metadata={"rol": user.rol, "client_ip": client_ip},
        )
        return AuthFlowResponse(
            status="PASSWORD_EXPIRED",
            message="Tu contraseña venció según la política del consultorio. Debés renovarla para continuar.",
            password_change_token=pwd_token,
            user=UserPublic.model_validate(user),
        )

    user.ultima_actividad = now_utc
    db.add(user)
    record_audit_event(
        db,
        accion=audit_action,
        id_usuario=user.id_usuario,
        metadata={"rol": user.rol, "client_ip": client_ip},
        fecha_hora=now_utc,
    )
    db.refresh(user)

    # Access token absolute lifetime covers up to 12h while live inactivity is strictly enforced at 30m via DB.
    # BUG-22: Stamp issued_at strictly after the audit event timestamp so newly issued tokens survive same-ms password changes.
    access_token = create_jwt_token(
        user_id=user.id_usuario,
        rol=user.rol,
        permiso_hce_especial=user.permiso_hce_especial,
        token_type="access",
        expires_minutes=max(params.timeout_inactividad_min * 2, 720),
        issued_at=now_utc + timedelta(microseconds=1000),
    )
    return AuthFlowResponse(
        status="AUTHENTICATED",
        message="Inicio de sesión exitoso.",
        access_token=access_token,
        user=UserPublic.model_validate(user),
        timeout_inactividad_min=params.timeout_inactividad_min,
        warning_inactividad_min=_warning_minutes(params.timeout_inactividad_min),
    )


def authenticate_user(db: Session, *, email: str, password: str, client_ip: str | None = None) -> AuthFlowResponse:
    normalized_email = email.strip().lower()
    user = db.scalar(select(UsuarioInterno).where(UsuarioInterno.email == normalized_email))

    # Always run Argon2id verification to avoid timing-based email enumeration.
    target_hash = user.hash_password if user is not None else _DUMMY_PASSWORD_HASH
    password_ok = verify_password(password, target_hash)

    if user is None or not user.activo or not password_ok:
        record_audit_event(
            db,
            accion="LOGIN_FALLIDO",
            id_usuario=user.id_usuario if user else None,
            metadata={"client_ip": client_ip, "reason": "invalid_credentials_or_inactive"},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales inválidas o usuario inactivo.",
        )

    if user.rol == "MEDICO" and not user.numero_matricula:
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=user.id_usuario,
            metadata={"reason": "RN-07 missing medical license"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="RN-07: El usuario médico no posee matrícula profesional registrada.",
        )

    params = get_or_create_parameters(db)
    now_utc = datetime.now(timezone.utc)
    today_ar = now_utc.astimezone(ARGENTINA_TZ).date()

    # Daily 2FA check (00:00–23:59 Argentina local calendar day)
    if user.fecha_ultimo_2fa_exitoso != today_ar:
        if not user.secret_2fa:
            plain_secret = generate_totp_secret()
            user.secret_2fa = encrypt_totp_secret(plain_secret)
            db.add(user)
            db.commit()
            db.refresh(user)
        else:
            plain_secret = decrypt_totp_secret(user.secret_2fa)

        challenge_token = create_jwt_token(
            user_id=user.id_usuario,
            rol=user.rol,
            permiso_hce_especial=user.permiso_hce_especial,
            token_type="mfa_challenge",
            expires_minutes=5,
        )
        settings = get_settings()
        allow_demo_totp = settings.demo_mode and user.email in SEED_DEMO_EMAILS
        demo_code = get_current_totp_code(plain_secret) if allow_demo_totp else None
        demo_uri = get_totp_provisioning_uri(plain_secret, user.email) if allow_demo_totp else None

        return AuthFlowResponse(
            status="2FA_REQUIRED",
            message="Primer ingreso del día: ingresá tu código 2FA TOTP de 6 dígitos.",
            challenge_token=challenge_token,
            user=UserPublic.model_validate(user),
            demo_totp_code=demo_code,
            demo_otpauth_uri=demo_uri,
        )

    return _issue_authenticated_response(
        db,
        user,
        params,
        now_utc,
        audit_action="LOGIN_EXITOSO_MISMO_DIA",
        client_ip=client_ip,
    )


def verify_daily_2fa(
    db: Session, *, challenge_token: str, code: str, client_ip: str | None = None
) -> AuthFlowResponse:
    try:
        payload = decode_jwt_token(challenge_token, expected_type="mfa_challenge")
        user_id = UUID(str(payload["sub"]))
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de desafío 2FA inválido o expirado.",
        ) from exc

    user = db.get(UsuarioInterno, user_id)
    if user is None or not user.activo or not user.secret_2fa:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario no válido para verificación 2FA.",
        )

    plain_secret = decrypt_totp_secret(user.secret_2fa)
    if not verify_and_consume_totp_code(user.id_usuario, plain_secret, code):
        record_audit_event(
            db,
            accion="2FA_FALLIDO",
            id_usuario=user.id_usuario,
            metadata={"rol": user.rol, "client_ip": client_ip},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Código 2FA inválido o expirado.",
        )

    now_utc = datetime.now(timezone.utc)
    user.fecha_ultimo_2fa_exitoso = now_utc.astimezone(ARGENTINA_TZ).date()
    db.add(user)
    db.flush()

    params = get_or_create_parameters(db)
    return _issue_authenticated_response(
        db,
        user,
        params,
        now_utc,
        audit_action="LOGIN_2FA_EXITOSO",
        client_ip=client_ip,
    )


def change_user_password(
    db: Session,
    *,
    current_password: str,
    new_password: str,
    password_change_token: str | None = None,
    authenticated_user: UsuarioInterno | None = None,
    client_ip: str | None = None,
) -> AuthFlowResponse:
    user: UsuarioInterno | None = authenticated_user
    if user is None:
        if not password_change_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Se requiere sesión activa o token de renovación de contraseña.",
            )
        try:
            payload = decode_jwt_token(password_change_token, expected_type="password_change")
            user = db.get(UsuarioInterno, UUID(str(payload["sub"])))
        except (jwt.PyJWTError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token de cambio de contraseña inválido o expirado.",
            ) from exc

    if user is None or not user.activo:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario inválido o inactivo.")

    if not verify_password(current_password, user.hash_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña actual es incorrecta.",
        )

    try:
        validate_password_strength(new_password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    history_limit = get_settings().password_history_size
    recent_hashes = db.scalars(
        select(UsuarioPasswordHistorial.hash_password)
        .where(UsuarioPasswordHistorial.id_usuario == user.id_usuario)
        .order_by(desc(UsuarioPasswordHistorial.fecha_registro))
        .limit(history_limit)
    ).all()

    for old_hash in [user.hash_password, *recent_hashes]:
        if verify_password(new_password, old_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"No podés reutilizar ninguna de tus últimas {history_limit} contraseñas.",
            )

    now_utc = datetime.now(timezone.utc)
    new_hash = hash_password(new_password)
    user.hash_password = new_hash
    user.fecha_ultimo_cambio_pwd = now_utc
    db.add(user)
    db.add(UsuarioPasswordHistorial(id_usuario=user.id_usuario, hash_password=new_hash))
    db.flush()

    params = get_or_create_parameters(db)
    return _issue_authenticated_response(
        db,
        user,
        params,
        now_utc,
        audit_action="CAMBIO_PASSWORD_EXITOSO",
        client_ip=client_ip,
    )


def logout_user(db: Session, user: UsuarioInterno) -> None:
    """Close active session server-side while keeping fecha_ultimo_2fa_exitoso for same-day relogin."""
    user.ultima_actividad = None
    db.add(user)
    record_audit_event(
        db,
        accion="LOGOUT",
        id_usuario=user.id_usuario,
        metadata={"rol": user.rol},
    )


def compute_session_status(db: Session, user: UsuarioInterno) -> SessionStatusResponse:
    params = get_or_create_parameters(db)
    timeout_minutes = params.timeout_inactividad_min
    warning_minutes = _warning_minutes(timeout_minutes)

    if user.ultima_actividad is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesión cerrada o expirada.",
            headers={"X-Session-Expired-Reason": "logged_out"},
        )

    last_act = user.ultima_actividad
    if last_act.tzinfo is None:
        last_act = last_act.replace(tzinfo=timezone.utc)

    now_utc = datetime.now(timezone.utc)
    idle_seconds = max(0, int((now_utc - last_act).total_seconds()))
    timeout_seconds = timeout_minutes * 60
    remaining_seconds = max(0, timeout_seconds - idle_seconds)

    if idle_seconds >= timeout_seconds:
        user.ultima_actividad = None
        db.add(user)
        record_audit_event(
            db,
            accion="SESION_EXPIRADA_TIMEOUT",
            id_usuario=user.id_usuario,
            metadata={"rol": user.rol, "timeout_minutes": timeout_minutes},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Sesión expirada por inactividad ({timeout_minutes} minutos).",
            headers={"X-Session-Expired-Reason": "inactivity_timeout"},
        )

    return SessionStatusResponse(
        authenticated=True,
        idle_seconds=idle_seconds,
        remaining_seconds=remaining_seconds,
        timeout_minutes=timeout_minutes,
        warning_minutes=warning_minutes,
        warning_active=idle_seconds >= warning_minutes * 60,
        ultima_actividad=last_act,
    )


def list_internal_users(db: Session) -> list[UsuarioInterno]:
    return list(db.scalars(select(UsuarioInterno).order_by(UsuarioInterno.rol, UsuarioInterno.nombre_completo)).all())


def create_internal_user(
    db: Session, *, payload: UserCreateRequest, actor: UsuarioInterno
) -> UsuarioInterno:
    try:
        validate_password_strength(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    pwd_hash = hash_password(payload.password)
    user = UsuarioInterno(
        email=payload.email,
        nombre_completo=payload.nombre_completo.strip(),
        hash_password=pwd_hash,
        rol=payload.rol,
        numero_matricula=payload.numero_matricula,
        permiso_hce_especial=payload.permiso_hce_especial,
        secret_2fa=encrypt_totp_secret(generate_totp_secret()),
        activo=True,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un usuario con ese email o número de matrícula (RN-07).",
        ) from exc

    db.add(UsuarioPasswordHistorial(id_usuario=user.id_usuario, hash_password=pwd_hash))
    record_audit_event(
        db,
        accion="ADMIN_CREAR_USUARIO",
        id_usuario=actor.id_usuario,
        metadata={"target_rol": user.rol, "tiene_matricula": bool(user.numero_matricula)},
    )
    db.refresh(user)
    return user


def update_internal_user(
    db: Session, *, user_id: UUID, payload: UserUpdateRequest, actor: UsuarioInterno
) -> UsuarioInterno:
    user = db.get(UsuarioInterno, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado.")

    updates = payload.model_dump(exclude_unset=True)

    if "permiso_hce_especial" in updates and user.rol == "ADMIN" and updates["permiso_hce_especial"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CA-03: El rol ADMIN no puede recibir permiso_hce_especial.",
        )

    if "numero_matricula" in updates and user.rol == "MEDICO" and not updates["numero_matricula"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="RN-07: No se puede eliminar la matrícula de un usuario MEDICO.",
        )

    if "activo" in updates and updates["activo"] is False:
        if user.id_usuario == actor.id_usuario:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No podés desactivar tu propia cuenta de Administrador.",
            )
        if user.rol == "ADMIN":
            active_admins = (
                db.scalar(
                    select(func.count())
                    .select_from(UsuarioInterno)
                    .where(UsuarioInterno.rol == "ADMIN", UsuarioInterno.activo.is_(True))
                )
                or 0
            )
            if active_admins <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="No se puede desactivar al último Administrador activo del sistema.",
                )

    for field_name, val in updates.items():
        setattr(user, field_name, val.strip() if isinstance(val, str) else val)

    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Número de matrícula duplicado (RN-07).",
        ) from exc

    record_audit_event(
        db,
        accion="ADMIN_ACTUALIZAR_USUARIO",
        id_usuario=actor.id_usuario,
        metadata={"target_user_id": str(user.id_usuario), "updated_fields": sorted(updates.keys())},
    )
    db.refresh(user)
    return user


def update_parameters(
    db: Session, *, payload: ParametrosUpdateRequest, actor: UsuarioInterno
) -> ParametroYBackup:
    params = get_or_create_parameters(db)
    updates = payload.model_dump(exclude_unset=True)
    for field_name, val in updates.items():
        setattr(params, field_name, val)
    db.add(params)
    record_audit_event(
        db,
        accion="ADMIN_ACTUALIZAR_PARAMETROS",
        id_usuario=actor.id_usuario,
        metadata={"updated_fields": sorted(updates.keys())},
    )
    db.refresh(params)
    return params


def list_admin_audit_events(
    db: Session, *, accion: str | None = None, limit: int = 100
) -> list[AuditEntryAdminResponse]:
    """Return technical audit events for ADMIN strictly excluding patient IDs and PII (CA-03 / Ley 25.326)."""
    safe_limit = max(1, min(limit, 500))
    stmt = (
        select(AuditoriaAccesoHCE, UsuarioInterno.rol)
        .outerjoin(UsuarioInterno, AuditoriaAccesoHCE.id_usuario == UsuarioInterno.id_usuario)
        .order_by(desc(AuditoriaAccesoHCE.fecha_hora))
        .limit(safe_limit)
    )
    if accion:
        stmt = stmt.where(AuditoriaAccesoHCE.accion == accion.strip().upper())

    rows = db.execute(stmt).all()
    return [
        AuditEntryAdminResponse(
            id_auditoria=entry.id_auditoria,
            fecha_hora=entry.fecha_hora,
            id_usuario=entry.id_usuario,
            rol_usuario=rol,
            accion=entry.accion,
            metadata=sanitize_audit_metadata_for_admin(entry.metadata_json),
        )
        for entry, rol in rows
    ]
