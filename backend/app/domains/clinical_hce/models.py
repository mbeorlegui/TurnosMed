from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class PacienteAlergia(Base):
    """Basal clinical profile: structured patient allergies (logical delete only, rendered in top alert banner)."""

    __tablename__ = "pacientes_alergias"
    __table_args__ = (
        CheckConstraint("tipo_alergia IN ('MEDICAMENTO', 'ALIMENTO', 'AMBIENTAL', 'OTRO')", name="tipo_alergia_valido"),
        CheckConstraint("severidad IN ('LEVE', 'MODERADA', 'GRAVE_ANAFILAXIA')", name="severidad_alergia_valida"),
    )

    id_alergia: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    id_paciente: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("pacientes.id_paciente", ondelete="RESTRICT"), index=True, nullable=False
    )
    alergeno: Mapped[str] = mapped_column(String(200), nullable=False)
    tipo_alergia: Mapped[str] = mapped_column(String(30), nullable=False)
    severidad: Mapped[str] = mapped_column(String(30), nullable=False)
    reaccion_observada: Mapped[str | None] = mapped_column(Text, nullable=True)
    fecha_registro: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    id_profesional_registra: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="RESTRICT"), nullable=False
    )
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    id_profesional_desactiva: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="RESTRICT"), nullable=True
    )
    fecha_desactivacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class PacienteAntecedente(Base):
    """Basal clinical profile: structured medical, surgical, family, and toxicological history (logical delete only)."""

    __tablename__ = "pacientes_antecedentes"
    __table_args__ = (
        CheckConstraint(
            "categoria IN ('MEDICO', 'QUIRURGICO', 'FAMILIAR', 'TOXICOLOGICO')",
            name="categoria_antecedente_valida",
        ),
    )

    id_antecedente: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    id_paciente: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("pacientes.id_paciente", ondelete="RESTRICT"), index=True, nullable=False
    )
    categoria: Mapped[str] = mapped_column(String(30), nullable=False)
    descripcion: Mapped[str] = mapped_column(Text, nullable=False)
    fecha_aproximada: Mapped[str | None] = mapped_column(String(50), nullable=True)
    observaciones: Mapped[str | None] = mapped_column(Text, nullable=True)
    fecha_registro: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    id_profesional_registra: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="RESTRICT"), nullable=False
    )
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    id_profesional_desactiva: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="RESTRICT"), nullable=True
    )
    fecha_desactivacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class PacienteMedicacionHabitual(Base):
    """Basal clinical profile: chronic/habitual medications (logical delete only)."""

    __tablename__ = "pacientes_medicacion_habitual"

    id_medicacion: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    id_paciente: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("pacientes.id_paciente", ondelete="RESTRICT"), index=True, nullable=False
    )
    principio_activo_o_nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    dosis_frecuencia: Mapped[str] = mapped_column(String(200), nullable=False)
    fecha_inicio: Mapped[date | None] = mapped_column(Date, nullable=True)
    fecha_registro: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    id_profesional_registra: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="RESTRICT"), nullable=False
    )
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    id_profesional_desactiva: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="RESTRICT"), nullable=True
    )
    fecha_desactivacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class HistoriaClinicaEntrada(Base):
    """Episodic clinical evolutions (BORRADOR_PENDIENTE or immutable CERRADA_INMUTABLE + Addenda RN-03)."""

    __tablename__ = "historia_clinica_entradas"
    __table_args__ = (
        CheckConstraint(
            "estado_entrada IN ('BORRADOR_PENDIENTE', 'CERRADA_INMUTABLE')",
            name="estado_entrada_valido",
        ),
    )

    id_entrada: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    id_paciente: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("pacientes.id_paciente", ondelete="RESTRICT"), index=True, nullable=False
    )
    id_profesional: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="RESTRICT"), index=True, nullable=False
    )
    id_turno: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("turnos.id_turno", ondelete="SET NULL"), index=True, nullable=True
    )
    estado_entrada: Mapped[str] = mapped_column(String(30), default="BORRADOR_PENDIENTE", nullable=False)
    motivo_consulta: Mapped[str] = mapped_column(String(500), nullable=False)
    evolucion_texto: Mapped[str] = mapped_column(Text, nullable=False)
    matricula_profesional_firma: Mapped[str | None] = mapped_column(String(64), nullable=True)
    id_entrada_padre: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("historia_clinica_entradas.id_entrada", ondelete="RESTRICT"), nullable=True
    )
    fecha_hora_registro: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class DocumentoAdjunto(Base):
    """Optional attachments stored in private S3/MinIO with strict category segregation (RN-05)."""

    __tablename__ = "documentos_adjuntos"
    __table_args__ = (
        CheckConstraint("categoria IN ('ADMINISTRATIVO', 'CLINICO')", name="categoria_documento_valida"),
        CheckConstraint("mime_type IN ('image/jpeg', 'image/png', 'application/pdf')", name="mime_type_valido"),
        CheckConstraint("tamano_bytes > 0 AND tamano_bytes <= 10485760", name="tamano_max_10mb"),
        CheckConstraint("subido_por_canal IN ('RECEPCION', 'WEB', 'WHATSAPP', 'MEDICO')", name="canal_adjunto_valido"),
    )

    id_documento: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    id_paciente: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("pacientes.id_paciente", ondelete="RESTRICT"), index=True, nullable=False
    )
    id_turno: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("turnos.id_turno", ondelete="SET NULL"), index=True, nullable=True
    )
    categoria: Mapped[str] = mapped_column(String(20), nullable=False)
    nombre_archivo_original: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    tamano_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    ruta_storage_privado: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    subido_por_canal: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
