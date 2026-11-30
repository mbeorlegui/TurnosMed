from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, status

from app.core.telemetry import telemetry_store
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
    AdminTelemetryResponse,
    AuditEntryAdminResponse,
    AuthFlowResponse,
    ChangePasswordRequest,
    DomainStatusResponse,
    LoginRequest,
    LogoutResponse,
    ParametrosResponse,
    ParametrosUpdateRequest,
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
    update_internal_user,
    update_parameters,
    verify_daily_2fa,
)

TAG_SECURITY = "Dominio 1 · Seguridad y Admin (security_admin)"

router = APIRouter(tags=[TAG_SECURITY])


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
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
    summary="Vista en vivo de telemetría HTTP, latencia (ms), tokens IA y eventos técnicos sin PII (exclusivo ADMIN)",
)
def admin_telemetry(
    _: AdminUser,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> AdminTelemetryResponse:
    return AdminTelemetryResponse(
        metrics=telemetry_store.snapshot_metrics(),
        recent_events=telemetry_store.recent_events(limit=limit),
        privacy_notice="Telemetría técnica sanitizada sin PII ni datos clínicos (Ley 25.326 / CA-03).",
    )
