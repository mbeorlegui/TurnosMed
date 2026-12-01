from datetime import date, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.core.database import Base

JSONVariant = JSONB().with_variant(JSON(), "sqlite")


class UsuarioInterno(Base):
    """Internal staff account (`ADMIN`, `MEDICO`, `RECEPCIONISTA`) with RN-07 constraint."""

    __tablename__ = "usuarios_internos"
    __table_args__ = (
        CheckConstraint("rol IN ('ADMIN', 'MEDICO', 'RECEPCIONISTA')", name="rol_valido"),
        CheckConstraint("rol != 'MEDICO' OR numero_matricula IS NOT NULL", name="rn07_matricula_obligatoria"),
    )

    id_usuario: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    nombre_completo: Mapped[str] = mapped_column(String(200), nullable=False)
    hash_password: Mapped[str] = mapped_column(String(255), nullable=False)
    rol: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    numero_matricula: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    permiso_hce_especial: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    secret_2fa: Mapped[str | None] = mapped_column(Text, nullable=True)
    fecha_ultimo_cambio_pwd: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    fecha_ultimo_2fa_exitoso: Mapped[date | None] = mapped_column(Date, nullable=True)
    ultima_actividad: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class UsuarioPasswordHistorial(Base):
    """Stores recent password hashes to prevent password reuse on expiration (RF-08)."""

    __tablename__ = "usuarios_password_historial"

    id_historial: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    id_usuario: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="CASCADE"), index=True, nullable=False
    )
    hash_password: Mapped[str] = mapped_column(String(255), nullable=False)
    fecha_registro: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AuditoriaAccesoHCE(Base):
    """Immutable audit log for HCE access, clinical downloads, and 403 security events."""

    __tablename__ = "auditoria_accesos_hce"

    id_auditoria: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    id_usuario: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="SET NULL"), index=True, nullable=True
    )
    fecha_hora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )
    id_paciente: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), index=True, nullable=True)
    accion: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column("metadata", JSONVariant, default=dict, nullable=False)


class ParametroYBackup(Base):
    """Singleton configuration table managed exclusively by ADMIN."""

    __tablename__ = "parametros_y_backups"
    __table_args__ = (
        CheckConstraint("id_parametro = 1", name="singleton_parametros"),
        CheckConstraint("horas_limite_cancelacion_bot >= 0", name="horas_cancelacion_no_negativa"),
        CheckConstraint("horas_recordatorio_wa >= 1", name="horas_recordatorio_positiva"),
        CheckConstraint("dias_vencimiento_password >= 1", name="dias_vencimiento_positivo"),
        CheckConstraint("timeout_inactividad_min >= 5", name="timeout_inactividad_minimo"),
        CheckConstraint("modo_whatsapp IN ('AUTOGESTION', 'HIBRIDO', 'RECEPCION')", name="modo_whatsapp_valido"),
        CheckConstraint("motor_bot IN ('REGLAS', 'LLM')", name="motor_bot_valido"),
        CheckConstraint("backup_frecuencia IN ('DIARIA', 'SEMANAL')", name="backup_frecuencia_valida"),
    )

    id_parametro: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    horas_limite_cancelacion_bot: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    horas_recordatorio_wa: Mapped[int] = mapped_column(Integer, default=48, nullable=False)
    dias_vencimiento_password: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    timeout_inactividad_min: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    modo_whatsapp: Mapped[str] = mapped_column(String(20), default="HIBRIDO", nullable=False)
    motor_bot: Mapped[str] = mapped_column(String(20), default="REGLAS", nullable=False)
    backup_auto_activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    backup_frecuencia: Mapped[str] = mapped_column(String(20), default="DIARIA", nullable=False)
    backup_hora_ejecucion: Mapped[str] = mapped_column(String(5), default="02:00", nullable=False)
    backup_retencion_dias: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    recovery_key_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    recovery_key_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    recovery_key_emitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    backup_auto_password_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class HistorialBackup(Base):
    """Execution history of encrypted .tmbak backups stored in private vault."""

    __tablename__ = "historial_backups"
    __table_args__ = (
        CheckConstraint("tipo IN ('AUTOMATICO', 'MANUAL')", name="backup_tipo_valido"),
        CheckConstraint("estado IN ('COMPLETADO', 'FALLIDO', 'RESTAURADO')", name="backup_estado_valido"),
    )

    id_backup: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    fecha_hora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    ruta_boveda: Mapped[str] = mapped_column(String(500), nullable=False)
    hash_hmac: Mapped[str] = mapped_column(String(128), nullable=False)
    tamano_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    estado: Mapped[str] = mapped_column(String(30), nullable=False)
    ejecutado_por: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="SET NULL"), nullable=True
    )
