from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, Response, UploadFile, status

from app.core.config import get_settings
from app.core.database import check_database_health, engine
from app.core.storage import check_storage_health
from app.core.telemetry import collect_server_metrics, telemetry_store
from app.domains.security_admin.backups import (
    apply_mode2_differential,
    configure_scheduled_backup_password,
    create_encrypted_backup,
    download_encrypted_backup_bytes,
    get_recovery_key_status,
    initialize_recovery_key,
    list_backup_history,
    preview_mode2_differential,
    restore_mode1_from_scratch,
    run_scheduled_backup,
)
from app.domains.security_admin.dependencies import (
    AdminUser,
    CurrentUser,
    DbSession,
    OptionalBearer,
    PassiveUser,
    get_current_user,
)
from app.domains.security_admin.models import UsuarioInterno
from app.domains.security_admin.schemas import (
    AdminTelemetryResetResponse,
    AdminTelemetryResponse,
    AuditEntryAdminResponse,
    AuthFlowResponse,
    BackupExecutionResponse,
    BackupHistoryItemResponse,
    ChangePasswordRequest,
    DomainStatusResponse,
    LoginRequest,
    LogoutResponse,
    ManualBackupRequest,
    Mode1RestoreResponse,
    Mode2ApplyResponse,
    Mode2PreviewResponse,
    ParametrosResponse,
    ParametrosUpdateRequest,
    RecoveryKeyInitRequest,
    RecoveryKeyInitResponse,
    RecoveryKeyStatusResponse,
    ScheduledBackupPasswordRequest,
    ScheduledBackupRunResponse,
    SessionStatusResponse,
    UserCreateRequest,
    UserPublic,
    UserUpdateRequest,
    Verify2FARequest,
)
from app.domains.security_admin.service import (
    authenticate_user,
    change_user_password,
    compute_session_status,
    create_internal_user,
    get_domain_status,
    get_or_create_parameters,
    list_admin_audit_events,
    list_internal_users,
    logout_user,
    record_audit_event,
    update_internal_user,
    update_parameters,
    verify_daily_2fa,
)

TAG_SECURITY = "Dominio 1 · Seguridad y Admin (security_admin)"

router = APIRouter(tags=[TAG_SECURITY])


MAX_BACKUP_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 MB hard cap (OWASP API4)


async def _read_upload_bounded(upload: UploadFile, *, max_bytes: int = MAX_BACKUP_UPLOAD_BYTES) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"El paquete .tmbak supera el tamaño máximo permitido ({max_bytes // (1024 * 1024)} MB).",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _client_ip(request: Request) -> str:
    if get_settings().trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            parts = [p.strip() for p in forwarded.split(",") if p.strip()]
            if parts:
                return parts[-1]
    return request.client.host if request.client else "unknown"


@router.get(
    "/api/v1/security/status",
    response_model=DomainStatusResponse,
    summary="Estado estructural del dominio security_admin",
)
def security_domain_status() -> DomainStatusResponse:
    return get_domain_status()


# --- Autenticación, 2FA Diario, Timeout 30m y Vencimiento de Contraseñas (RF-08) ---


@router.post(
    "/api/v1/auth/login",
    response_model=AuthFlowResponse,
    summary="Iniciar sesión (password + 2FA diario obligatorio + chequeo de contraseña vencida)",
)
def login(payload: LoginRequest, request: Request, db: DbSession) -> AuthFlowResponse:
    return authenticate_user(db, email=payload.email, password=payload.password, client_ip=_client_ip(request))


@router.post(
    "/api/v1/auth/2fa/verify",
    response_model=AuthFlowResponse,
    summary="Verificar código TOTP 2FA diario (00:00–23:59)",
)
def verify_2fa(payload: Verify2FARequest, request: Request, db: DbSession) -> AuthFlowResponse:
    return verify_daily_2fa(
        db,
        challenge_token=payload.challenge_token,
        code=payload.code,
        client_ip=_client_ip(request),
    )


@router.post(
    "/api/v1/auth/change-password",
    response_model=AuthFlowResponse,
    summary="Renovar contraseña (vencida o voluntaria) bloqueando reutilización de claves recientes",
)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    credentials: OptionalBearer,
    db: DbSession,
) -> AuthFlowResponse:
    auth_user: UsuarioInterno | None = None
    if credentials is not None and not payload.password_change_token:
        auth_user = get_current_user(credentials=credentials, db=db)

    return change_user_password(
        db,
        current_password=payload.current_password,
        new_password=payload.new_password,
        password_change_token=payload.password_change_token,
        authenticated_user=auth_user,
        client_ip=_client_ip(request),
    )


@router.get(
    "/api/v1/auth/me",
    response_model=UserPublic,
    summary="Perfil del usuario autenticado (renueva ultima_actividad)",
)
def auth_me(user: CurrentUser) -> UserPublic:
    return UserPublic.model_validate(user)


@router.get(
    "/api/v1/auth/session-status",
    response_model=SessionStatusResponse,
    summary="Estado del reloj de inactividad (aviso 28m / expiración 30m) sin reiniciar el contador",
)
def session_status(user: PassiveUser, db: DbSession) -> SessionStatusResponse:
    return compute_session_status(db, user)


@router.post(
    "/api/v1/auth/logout",
    response_model=LogoutResponse,
    summary="Cerrar sesión activa (reingreso el mismo día no repite 2FA)",
)
def logout(user: CurrentUser, db: DbSession) -> LogoutResponse:
    logout_user(db, user)
    return LogoutResponse(detail="Sesión cerrada correctamente.")


# --- Panel Técnico Exclusivo Administrador (Sin Acceso a Pacientes ni HCE — CA-03) ---


@router.get(
    "/api/v1/admin/users",
    response_model=list[UserPublic],
    summary="Listar usuarios internos y matrículas (exclusivo ADMIN)",
)
def admin_list_users(_: AdminUser, db: DbSession) -> list[UserPublic]:
    return [UserPublic.model_validate(u) for u in list_internal_users(db)]


@router.post(
    "/api/v1/admin/users",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Crear usuario interno validando matrícula obligatoria RN-07 (exclusivo ADMIN)",
)
def admin_create_user(payload: UserCreateRequest, actor: AdminUser, db: DbSession) -> UserPublic:
    user = create_internal_user(db, payload=payload, actor=actor)
    return UserPublic.model_validate(user)


@router.patch(
    "/api/v1/admin/users/{user_id}",
    response_model=UserPublic,
    summary="Actualizar usuario interno, matrícula o permiso ABAC HCE (exclusivo ADMIN)",
)
def admin_update_user(
    user_id: UUID,
    payload: UserUpdateRequest,
    actor: AdminUser,
    db: DbSession,
) -> UserPublic:
    user = update_internal_user(db, user_id=user_id, payload=payload, actor=actor)
    return UserPublic.model_validate(user)


@router.get(
    "/api/v1/admin/parameters",
    response_model=ParametrosResponse,
    summary="Obtener parámetros de seguridad, WhatsApp y backups (exclusivo ADMIN)",
)
def admin_get_parameters(_: AdminUser, db: DbSession) -> ParametrosResponse:
    return ParametrosResponse.model_validate(get_or_create_parameters(db))


@router.put(
    "/api/v1/admin/parameters",
    response_model=ParametrosResponse,
    summary="Actualizar parámetros del consultorio y bot (exclusivo ADMIN)",
)
def admin_update_parameters(
    payload: ParametrosUpdateRequest,
    actor: AdminUser,
    db: DbSession,
) -> ParametrosResponse:
    return ParametrosResponse.model_validate(update_parameters(db, payload=payload, actor=actor))


@router.get(
    "/api/v1/admin/audit",
    response_model=list[AuditEntryAdminResponse],
    summary="Auditoría técnica y de seguridad sin datos de pacientes (exclusivo ADMIN)",
)
def admin_audit_log(
    _: AdminUser,
    db: DbSession,
    accion: Annotated[str | None, Query(max_length=80)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[AuditEntryAdminResponse]:
    return list_admin_audit_events(db, accion=accion, limit=limit)


@router.get(
    "/api/v1/admin/telemetry",
    response_model=AdminTelemetryResponse,
    summary="Vista en vivo de telemetría HTTP, servidor, dependencias, latencia (ms), tokens IA y eventos técnicos sin PII (exclusivo ADMIN)",
)
def admin_telemetry(
    _: AdminUser,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> AdminTelemetryResponse:
    settings = get_settings()
    return AdminTelemetryResponse(
        metrics=telemetry_store.snapshot_metrics(),
        server=collect_server_metrics(engine),
        dependencies={
            "postgresql": check_database_health(),
            "object_storage": check_storage_health(settings),
        },
        runtime={
            "service": settings.app_name,
            "version": settings.app_version,
            "environment": settings.app_env,
            "demo_mode": settings.demo_mode,
            "llm_provider": settings.llm_provider,
            "llm_model": settings.active_llm_model,
            "rate_limit_per_ip_per_min": settings.rate_limit_ip_per_minute,
            "rate_limit_per_user_per_min": settings.rate_limit_user_per_minute,
            "rate_limit_auth_per_ip_per_min": settings.rate_limit_auth_per_minute,
        },
        recent_events=telemetry_store.recent_events(limit=limit),
        privacy_notice="Telemetría técnica sanitizada sin PII ni datos clínicos (Ley 25.326 / CA-03).",
    )


@router.post(
    "/api/v1/admin/telemetry/reset",
    response_model=AdminTelemetryResetResponse,
    summary="Reiniciar contadores de telemetría en memoria y registrar evento en auditoría (exclusivo ADMIN)",
)
def admin_reset_telemetry(
    actor: AdminUser,
    db: DbSession,
) -> AdminTelemetryResetResponse:
    telemetry_store.reset()
    now = datetime.now(timezone.utc)
    record_audit_event(
        db,
        accion="ADMIN_TELEMETRY_RESET",
        id_usuario=actor.id_usuario,
        metadata={"scope": "in_memory_telemetry", "reset_at": now.isoformat()},
    )
    return AdminTelemetryResetResponse(
        detail="Contadores de telemetría en memoria reiniciados correctamente.",
        reset_at=now,
    )


# --- Backups Cifrados .tmbak y Doble Modo de Restauración (Exclusivo ADMIN — RF-08, H-02, H-04) ---


@router.get(
    "/api/v1/admin/backups/recovery-key/status",
    response_model=RecoveryKeyStatusResponse,
    summary="Estado de inicialización de Recovery Key física (H-02) y clave de backup automático",
)
def admin_recovery_key_status(_: AdminUser, db: DbSession) -> RecoveryKeyStatusResponse:
    return get_recovery_key_status(db)


@router.post(
    "/api/v1/admin/backups/recovery-key/initialize",
    response_model=RecoveryKeyInitResponse,
    summary="Emitir Clave Maestra de Recuperación física (H-02) para resguardo de dirección médica",
)
def admin_recovery_key_init(
    payload: RecoveryKeyInitRequest, actor: AdminUser, db: DbSession
) -> RecoveryKeyInitResponse:
    return initialize_recovery_key(db, actor=actor, force_rotate=payload.force_rotate)


@router.put(
    "/api/v1/admin/backups/schedule-password",
    response_model=RecoveryKeyStatusResponse,
    summary="Configurar contraseña cifrada para backups automáticos programados",
)
def admin_set_schedule_backup_password(
    payload: ScheduledBackupPasswordRequest, actor: AdminUser, db: DbSession
) -> RecoveryKeyStatusResponse:
    return configure_scheduled_backup_password(db, backup_password=payload.backup_password, actor=actor)


@router.get(
    "/api/v1/admin/backups",
    response_model=list[BackupHistoryItemResponse],
    summary="Listar historial de copias de seguridad cifradas (.tmbak)",
)
def admin_list_backups(
    _: AdminUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[BackupHistoryItemResponse]:
    return list_backup_history(db, limit=limit)


@router.post(
    "/api/v1/admin/backups/manual",
    response_model=BackupExecutionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ejecutar copia de seguridad manual cifrada (.tmbak con AES-256-GCM + HMAC-SHA256)",
)
def admin_run_manual_backup(
    payload: ManualBackupRequest, actor: AdminUser, db: DbSession
) -> BackupExecutionResponse:
    return create_encrypted_backup(db, backup_password=payload.backup_password, tipo="MANUAL", actor=actor)


@router.post(
    "/api/v1/admin/backups/scheduled/run",
    response_model=ScheduledBackupRunResponse,
    summary="Ejecutar backup automático programado y aplicar política de retención",
)
def admin_run_scheduled_backup(
    actor: AdminUser,
    db: DbSession,
    force: Annotated[bool, Query()] = False,
) -> ScheduledBackupRunResponse:
    return run_scheduled_backup(db, actor=actor, force=force)


@router.get(
    "/api/v1/admin/backups/{backup_id}/download",
    summary="Descargar paquete propietario cifrado .tmbak (ilegible fuera de TurnosMed; nunca texto plano)",
)
def admin_download_backup(backup_id: UUID, actor: AdminUser, db: DbSession) -> Response:
    data, filename = download_encrypted_backup_bytes(db, backup_id=backup_id, actor=actor)
    return Response(
        content=data,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/api/v1/admin/backups/restore/mode1",
    response_model=Mode1RestoreResponse,
    summary="Modo 1 — Restauración Completa desde Cero (Disaster Recovery / Servidor Nuevo con Recovery Key H-02)",
)
async def admin_restore_mode1(
    actor: AdminUser,
    db: DbSession,
    backup_password: Annotated[str, Form(min_length=8, max_length=128)],
    recovery_key: Annotated[str | None, Form()] = None,
    backup_id: Annotated[UUID | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
) -> Mode1RestoreResponse:
    uploaded = await _read_upload_bounded(file) if file is not None else None
    return restore_mode1_from_scratch(
        db,
        backup_password=backup_password,
        recovery_key=recovery_key,
        backup_id=backup_id,
        uploaded_bytes=uploaded,
        actor=actor,
    )


@router.post(
    "/api/v1/admin/backups/restore/mode2/preview",
    response_model=Mode2PreviewResponse,
    summary="Modo 2 — Previsualización Diferencial por UUID y updated_at (solo métricas agregadas, sin PII — H-04)",
)
async def admin_restore_mode2_preview(
    actor: AdminUser,
    db: DbSession,
    backup_password: Annotated[str, Form(min_length=8, max_length=128)],
    recovery_key: Annotated[str | None, Form()] = None,
    backup_id: Annotated[UUID | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
) -> Mode2PreviewResponse:
    uploaded = await _read_upload_bounded(file) if file is not None else None
    return preview_mode2_differential(
        db,
        backup_password=backup_password,
        recovery_key=recovery_key,
        backup_id=backup_id,
        uploaded_bytes=uploaded,
        actor=actor,
    )


@router.post(
    "/api/v1/admin/backups/restore/mode2/apply",
    response_model=Mode2ApplyResponse,
    summary="Modo 2 — Aplicar Actualización Diferencial (inserta faltantes sin pisar cambios recientes ni HCE RN-03 — H-04)",
)
async def admin_restore_mode2_apply(
    actor: AdminUser,
    db: DbSession,
    backup_password: Annotated[str, Form(min_length=8, max_length=128)],
    recovery_key: Annotated[str | None, Form()] = None,
    backup_id: Annotated[UUID | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
) -> Mode2ApplyResponse:
    uploaded = await _read_upload_bounded(file) if file is not None else None
    return apply_mode2_differential(
        db,
        backup_password=backup_password,
        recovery_key=recovery_key,
        backup_id=backup_id,
        uploaded_bytes=uploaded,
        actor=actor,
    )
