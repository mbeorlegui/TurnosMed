from datetime import date, datetime, time
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.core.database import Base

JSONVariant = JSONB().with_variant(JSON(), "sqlite")

TURNO_ESTADOS = (
    "SOLICITADO",
    "RESERVADO",
    "CONFIRMADO",
    "EN_SALA_DE_ESPERA",
    "EN_ATENCION",
    "FINALIZADO",
    "CANCELADO",
    "REPROGRAMACION_PENDIENTE",
    "AUSENTE",
)


class Paciente(Base):
    """Administrative patient registry (never accessible by ADMIN; isolated from clinical_hce)."""

    __tablename__ = "pacientes"

    id_paciente: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    dni: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    nombre_completo: Mapped[str] = mapped_column(String(200), nullable=False)
    telefono_whatsapp: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    obra_social_prepaga: Mapped[str | None] = mapped_column(String(120), nullable=True)
    nro_afiliado: Mapped[str | None] = mapped_column(String(80), nullable=True)
    fecha_alta: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Especialidad(Base):
    """Medical specialties offered by the clinic."""

    __tablename__ = "especialidades"

    id_especialidad: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    nombre: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String(300), nullable=True)
    activa: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AgendaDisponibilidad(Base):
    """Weekly availability slots and appointment durations per professional and specialty."""

    __tablename__ = "agendas_disponibilidad"
    __table_args__ = (
        CheckConstraint("dia_semana BETWEEN 0 AND 6", name="dia_semana_valido"),
        CheckConstraint("duracion_minutos > 0", name="duracion_positiva"),
        CheckConstraint("hora_fin > hora_inicio", name="rango_horario_valido"),
    )

    id_agenda: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    id_profesional: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="RESTRICT"), index=True, nullable=False
    )
    id_especialidad: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("especialidades.id_especialidad", ondelete="RESTRICT"), index=True, nullable=False
    )
    dia_semana: Mapped[int] = mapped_column(Integer, nullable=False)
    hora_inicio: Mapped[time] = mapped_column(Time, nullable=False)
    hora_fin: Mapped[time] = mapped_column(Time, nullable=False)
    duracion_minutos: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    activa: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AgendaExcepcionDia(Base):
    """Per-date schedule override configured by a doctor (custom hours or day off, extendable to date ranges)."""

    __tablename__ = "agenda_excepciones_dia"
    __table_args__ = (
        UniqueConstraint("id_profesional", "fecha", name="uq_excepcion_profesional_fecha"),
        CheckConstraint("duracion_minutos > 0", name="excepcion_duracion_positiva"),
        CheckConstraint(
            "no_atiende = true OR (hora_inicio IS NOT NULL AND hora_fin IS NOT NULL "
            "AND hora_fin > hora_inicio AND id_especialidad IS NOT NULL)",
            name="excepcion_rango_valido",
        ),
    )

    id_excepcion: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    id_profesional: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="RESTRICT"), index=True, nullable=False
    )
    id_especialidad: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("especialidades.id_especialidad", ondelete="RESTRICT"), index=True, nullable=True
    )
    fecha: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    no_atiende: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hora_inicio: Mapped[time | None] = mapped_column(Time, nullable=True)
    hora_fin: Mapped[time | None] = mapped_column(Time, nullable=True)
    duracion_minutos: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    motivo: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class BloqueoAgenda(Base):
    """Scheduled blocks (vacations, absences, one-off blocks) on a professional's calendar."""

    __tablename__ = "bloqueos_agenda"
    __table_args__ = (CheckConstraint("fecha_hora_fin > fecha_hora_inicio", name="rango_bloqueo_valido"),)

    id_bloqueo: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    id_profesional: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="RESTRICT"), index=True, nullable=False
    )
    fecha_hora_inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fecha_hora_fin: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    motivo: Mapped[str] = mapped_column(String(255), nullable=False)
    creado_por: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Turno(Base):
    """Multi-channel appointment with partial unique anti-collision index (RN-02) and 9-state lifecycle."""

    __tablename__ = "turnos"
    __table_args__ = (
        CheckConstraint("canal_origen IN ('RECEPCION', 'WEB', 'WHATSAPP')", name="canal_origen_valido"),
        CheckConstraint(
            "estado IN ('SOLICITADO', 'RESERVADO', 'CONFIRMADO', 'EN_SALA_DE_ESPERA', "
            "'EN_ATENCION', 'FINALIZADO', 'CANCELADO', 'REPROGRAMACION_PENDIENTE', 'AUSENTE')",
            name="estado_turno_valido",
        ),
        CheckConstraint("duracion_minutos > 0", name="turno_duracion_positiva"),
        Index(
            "uq_turnos_slot_activo",
            "id_profesional",
            "fecha_hora_inicio",
            unique=True,
            postgresql_where=text("es_sobreturno = false AND estado NOT IN ('CANCELADO', 'REPROGRAMACION_PENDIENTE')"),
        ),
    )

    id_turno: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    id_paciente: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("pacientes.id_paciente", ondelete="RESTRICT"), index=True, nullable=False
    )
    id_profesional: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="RESTRICT"), index=True, nullable=False
    )
    id_especialidad: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("especialidades.id_especialidad", ondelete="SET NULL"), nullable=True
    )
    fecha_hora_inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    duracion_minutos: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    es_sobreturno: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    canal_origen: Mapped[str] = mapped_column(String(20), nullable=False)
    estado: Mapped[str] = mapped_column(String(30), default="SOLICITADO", index=True, nullable=False)
    hora_llegada_sala: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    bloqueo_expira_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    observaciones: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class SesionWhatsAppHandoff(Base):
    """Hybrid WhatsApp session state and Reception handoff ticket (RF-03)."""

    __tablename__ = "sesiones_whatsapp_handoff"
    __table_args__ = (
        CheckConstraint("modo_actual IN ('BOT_REGLAS', 'BOT_LLM', 'HANDOFF_RECEPCION')", name="modo_actual_valido"),
        CheckConstraint("estado_ticket IN ('ABIERTO', 'EN_ATENCION', 'RESUELTO', 'EXPIRADO')", name="estado_ticket_valido"),
    )

    id_sesion: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    id_paciente: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("pacientes.id_paciente", ondelete="SET NULL"), index=True, nullable=True
    )
    telefono_whatsapp: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    modo_actual: Mapped[str] = mapped_column(String(30), default="BOT_REGLAS", nullable=False)
    resumen_contexto: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    estado_ticket: Mapped[str] = mapped_column(String(30), default="ABIERTO", index=True, nullable=False)
    es_alerta_cancelacion_tardia: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    id_recepcionista_asignado: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("usuarios_internos.id_usuario", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
