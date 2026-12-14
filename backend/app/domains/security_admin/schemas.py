from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

RolUsuario = Literal["ADMIN", "MEDICO", "RECEPCIONISTA"]
ModoWhatsApp = Literal["AUTOGESTION", "HIBRIDO", "RECEPCION"]
MotorBot = Literal["REGLAS", "LLM"]
BackupFrecuencia = Literal["DIARIA", "SEMANAL"]


class DomainStatusResponse(BaseModel):
    domain: str
    status: str
    phase_ready: str
    responsibilities: list[str]
    trust_boundary: str


class UserPublic(BaseModel):
    id_usuario: UUID
    email: str
    nombre_completo: str
    rol: RolUsuario
    numero_matricula: str | None = None
    permiso_hce_especial: bool
    fecha_ultimo_cambio_pwd: datetime
    fecha_ultimo_2fa_exitoso: date | None = None
    activo: bool

    model_config = {"from_attributes": True}


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class Verify2FARequest(BaseModel):
    challenge_token: str = Field(..., min_length=10)
    code: str = Field(..., min_length=6, max_length=8)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)
    password_change_token: str | None = None


class AuthFlowResponse(BaseModel):
    status: Literal["AUTHENTICATED", "2FA_REQUIRED", "PASSWORD_EXPIRED"]
    message: str
    access_token: str | None = None
    token_type: str = "bearer"
    challenge_token: str | None = None
    password_change_token: str | None = None
    user: UserPublic | None = None
    timeout_inactividad_min: int | None = None
    warning_inactividad_min: int | None = None
    # Populated ONLY when DEMO_MODE=true for auditable 2FA demos (grill-me.md P6)
    demo_totp_code: str | None = None
    demo_otpauth_uri: str | None = None


class SessionStatusResponse(BaseModel):
    authenticated: bool
    idle_seconds: int
    remaining_seconds: int
    timeout_minutes: int
    warning_minutes: int
    warning_active: bool
    ultima_actividad: datetime


class LogoutResponse(BaseModel):
    detail: str
    relogin_same_day_skips_2fa: bool = True


class UserCreateRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    nombre_completo: str = Field(..., min_length=2, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    rol: RolUsuario
    numero_matricula: str | None = Field(default=None, max_length=64)
    permiso_hce_especial: bool = False

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Email inválido.")
        return cleaned

    @field_validator("numero_matricula")
    @classmethod
    def normalize_matricula(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def validate_rn07_and_abac(self) -> "UserCreateRequest":
        if self.rol == "MEDICO" and not self.numero_matricula:
            raise ValueError("RN-07: Todo usuario con rol MEDICO requiere numero_matricula obligatorio.")
        if self.rol == "ADMIN" and self.permiso_hce_especial:
            raise ValueError("CA-03: El rol ADMIN no puede tener permiso_hce_especial.")
        return self


class UserUpdateRequest(BaseModel):
    nombre_completo: str | None = Field(default=None, min_length=2, max_length=200)
    numero_matricula: str | None = Field(default=None, max_length=64)
    permiso_hce_especial: bool | None = None
    activo: bool | None = None

    @field_validator("numero_matricula")
    @classmethod
    def normalize_matricula(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ParametrosResponse(BaseModel):
    horas_limite_cancelacion_bot: int
    horas_recordatorio_wa: int
    dias_vencimiento_password: int
    timeout_inactividad_min: int
    modo_whatsapp: ModoWhatsApp
    motor_bot: MotorBot
    backup_auto_activo: bool
    backup_frecuencia: BackupFrecuencia
    backup_hora_ejecucion: str
    backup_retencion_dias: int
    updated_at: datetime

    model_config = {"from_attributes": True}


class ParametrosUpdateRequest(BaseModel):
    horas_limite_cancelacion_bot: int | None = Field(default=None, ge=0, le=720)
    horas_recordatorio_wa: int | None = Field(default=None, ge=1, le=168)
    dias_vencimiento_password: int | None = Field(default=None, ge=1, le=365)
    timeout_inactividad_min: int | None = Field(default=None, ge=5, le=240)
    modo_whatsapp: ModoWhatsApp | None = None
    motor_bot: MotorBot | None = None
    backup_auto_activo: bool | None = None
    backup_frecuencia: BackupFrecuencia | None = None
    backup_hora_ejecucion: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    backup_retencion_dias: int | None = Field(default=None, ge=1, le=365)


class AuditEntryAdminResponse(BaseModel):
    """Technical audit record for ADMIN (strictly zero patient IDs, zero PII, zero clinical content)."""

    id_auditoria: UUID
    fecha_hora: datetime
    id_usuario: UUID | None = None
    rol_usuario: str | None = None
    accion: str
    metadata: dict[str, Any]


class AdminTelemetryResponse(BaseModel):
    metrics: dict[str, Any]
    server: dict[str, Any] = Field(default_factory=dict)
    dependencies: dict[str, Any] = Field(default_factory=dict)
    runtime: dict[str, Any] = Field(default_factory=dict)
    recent_events: list[dict[str, Any]]
    privacy_notice: str


class AdminTelemetryResetResponse(BaseModel):
    detail: str
    reset_at: datetime


# --- Backups Cifrados .tmbak y Doble Modo de Restauración (Fase 7 — RF-08, H-02, H-04) ---


class RecoveryKeyStatusResponse(BaseModel):
    initialized: bool
    fingerprint: str | None = None
    emitted_at: datetime | None = None
    auto_backup_password_configured: bool


class RecoveryKeyInitRequest(BaseModel):
    force_rotate: bool = False


class RecoveryKeyInitResponse(BaseModel):
    recovery_key: str
    fingerprint: str
    emitted_at: datetime
    warning: str


class ScheduledBackupPasswordRequest(BaseModel):
    backup_password: str = Field(..., min_length=8, max_length=128)


class ManualBackupRequest(BaseModel):
    backup_password: str = Field(..., min_length=8, max_length=128)


class BackupHistoryItemResponse(BaseModel):
    id_backup: UUID
    fecha_hora: datetime
    tipo: Literal["AUTOMATICO", "MANUAL"]
    ruta_boveda: str
    hash_hmac: str
    tamano_bytes: int
    estado: Literal["COMPLETADO", "FALLIDO", "RESTAURADO"]
    ejecutado_por: UUID | None = None

    model_config = {"from_attributes": True}


class BackupExecutionResponse(BaseModel):
    id_backup: UUID
    fecha_hora: datetime
    tipo: Literal["AUTOMATICO", "MANUAL"]
    ruta_boveda: str
    hash_hmac: str
    tamano_bytes: int
    estado: Literal["COMPLETADO", "FALLIDO", "RESTAURADO"]
    conteos_por_tabla: dict[str, int]
    adjuntos_empaquetados: int


class ScheduledBackupRunResponse(BaseModel):
    executed: bool
    reason: str
    backup: BackupExecutionResponse | None = None
    purged_by_retention: int


class Mode1RestoreResponse(BaseModel):
    backup_id: str
    unwrapped_via: str
    hmac_verified: bool
    registros_restaurados_por_tabla: dict[str, int]
    adjuntos_restaurados: int
    detail: str


class Mode2TableDiffResponse(BaseModel):
    tabla: str
    total_en_backup: int
    faltantes_a_insertar: int
    desactualizados_a_reparar: int
    preservados_mas_recientes: int
    omitidos_por_inmutabilidad_rn03: int


class Mode2PreviewResponse(BaseModel):
    backup_id: str
    backup_created_at: str
    hmac_verified: bool
    unwrapped_via: str
    tablas: list[Mode2TableDiffResponse]
    total_faltantes_a_insertar: int
    total_desactualizados_a_reparar: int
    total_preservados_mas_recientes: int
    adjuntos_faltantes_a_restaurar: int
    privacy_notice: str


class Mode2ApplyResponse(BaseModel):
    backup_id: str
    hmac_verified: bool
    registros_insertados: int
    registros_reparados: int
    registros_preservados_mas_recientes: int
    adjuntos_restaurados: int
    tablas: list[Mode2TableDiffResponse]
    detail: str

