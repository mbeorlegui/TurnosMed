from datetime import date, datetime, time
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

CanalOrigen = Literal["RECEPCION", "WEB", "WHATSAPP"]
ModoOperacionWA = Literal["AUTOGESTION", "HIBRIDO", "RECEPCION"]
MotorBotWA = Literal["REGLAS", "LLM"]
ModoSesionWA = Literal["BOT_REGLAS", "BOT_LLM", "HANDOFF_RECEPCION"]
EstadoTicketWA = Literal["ABIERTO", "EN_ATENCION", "RESUELTO", "EXPIRADO"]
EstadoTurno = Literal[
    "SOLICITADO",
    "RESERVADO",
    "CONFIRMADO",
    "EN_SALA_DE_ESPERA",
    "EN_ATENCION",
    "FINALIZADO",
    "CANCELADO",
    "REPROGRAMACION_PENDIENTE",
    "AUSENTE",
]


class SchedulingDomainStatusResponse(BaseModel):
    domain: str
    status: str
    phase_ready: str
    responsibilities: list[str]
    trust_boundary: str


# --- Especialidades y Agendas Base (RF-01) ---


class EspecialidadCreate(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=120)
    descripcion: str | None = Field(default=None, max_length=300)


class EspecialidadUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    descripcion: str | None = Field(default=None, max_length=300)
    activa: bool | None = None


class EspecialidadResponse(BaseModel):
    id_especialidad: UUID
    nombre: str
    descripcion: str | None = None
    activa: bool

    model_config = {"from_attributes": True}


class ProfesionalPublicResponse(BaseModel):
    id_usuario: UUID
    nombre_completo: str
    numero_matricula: str
    especialidades: list[EspecialidadResponse]


class AgendaCreate(BaseModel):
    id_profesional: UUID
    id_especialidad: UUID
    dia_semana: int = Field(..., ge=0, le=6, description="0=Lunes .. 6=Domingo")
    hora_inicio: time
    hora_fin: time
    duracion_minutos: int = Field(default=30, ge=5, le=240)

    @model_validator(mode="after")
    def validate_range(self) -> "AgendaCreate":
        if self.hora_fin <= self.hora_inicio:
            raise ValueError("hora_fin debe ser posterior a hora_inicio.")
        return self


class AgendaUpdate(BaseModel):
    id_especialidad: UUID | None = None
    dia_semana: int | None = Field(default=None, ge=0, le=6)
    hora_inicio: time | None = None
    hora_fin: time | None = None
    duracion_minutos: int | None = Field(default=None, ge=5, le=240)
    activa: bool | None = None


class AgendaResponse(BaseModel):
    id_agenda: UUID
    id_profesional: UUID
    profesional_nombre: str | None = None
    id_especialidad: UUID
    especialidad_nombre: str | None = None
    dia_semana: int
    hora_inicio: time
    hora_fin: time
    duracion_minutos: int
    activa: bool
    updated_at: datetime


class MyScheduleCreate(BaseModel):
    id_especialidad: UUID
    dia_semana: int = Field(..., ge=0, le=6, description="0=Lunes .. 6=Domingo")
    hora_inicio: time
    hora_fin: time
    duracion_minutos: int = Field(default=30, ge=5, le=240)

    @model_validator(mode="after")
    def validate_range(self) -> "MyScheduleCreate":
        if self.hora_fin <= self.hora_inicio:
            raise ValueError("hora_fin debe ser posterior a hora_inicio.")
        return self


class MyGeneralScheduleApplyRequest(BaseModel):
    id_especialidad: UUID
    dias_semana: list[int] = Field(..., min_length=1, max_length=7)
    hora_inicio: time
    hora_fin: time
    duracion_minutos: int = Field(default=30, ge=5, le=240)
    reemplazar_existentes: bool = True

    @model_validator(mode="after")
    def validate_general(self) -> "MyGeneralScheduleApplyRequest":
        if self.hora_fin <= self.hora_inicio:
            raise ValueError("hora_fin debe ser posterior a hora_inicio.")
        cleaned = sorted({int(d) for d in self.dias_semana})
        if any(d < 0 or d > 6 for d in cleaned):
            raise ValueError("dias_semana debe contener valores entre 0 (Lunes) y 6 (Domingo).")
        self.dias_semana = cleaned
        return self


class AgendaExcepcionBatchRequest(BaseModel):
    fecha_inicio: date
    fecha_fin: date | None = None
    solo_dias_laborables: bool = False
    no_atiende: bool = False
    id_especialidad: UUID | None = None
    hora_inicio: time | None = None
    hora_fin: time | None = None
    duracion_minutos: int = Field(default=30, ge=5, le=240)
    motivo: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def validate_override(self) -> "AgendaExcepcionBatchRequest":
        end = self.fecha_fin or self.fecha_inicio
        if end < self.fecha_inicio:
            raise ValueError("fecha_fin debe ser igual o posterior a fecha_inicio.")
        if (end - self.fecha_inicio).days > 60:
            raise ValueError("No se puede extender un horario especial más de 60 días por vez.")
        self.fecha_fin = end
        if not self.no_atiende:
            if self.id_especialidad is None:
                raise ValueError("Debés seleccionar una especialidad para el horario especial.")
            if self.hora_inicio is None or self.hora_fin is None:
                raise ValueError("Debés indicar hora_inicio y hora_fin para el horario especial.")
            if self.hora_fin <= self.hora_inicio:
                raise ValueError("hora_fin debe ser posterior a hora_inicio.")
        return self


class AgendaExcepcionResponse(BaseModel):
    id_excepcion: UUID
    id_profesional: UUID
    profesional_nombre: str | None = None
    id_especialidad: UUID | None = None
    especialidad_nombre: str | None = None
    fecha: date
    no_atiende: bool
    hora_inicio: time | None = None
    hora_fin: time | None = None
    duracion_minutos: int
    motivo: str | None = None
    updated_at: datetime


class BloqueoAgendaCreate(BaseModel):
    id_profesional: UUID
    fecha_hora_inicio: datetime
    fecha_hora_fin: datetime
    motivo: str = Field(..., min_length=3, max_length=255)

    @model_validator(mode="after")
    def validate_range(self) -> "BloqueoAgendaCreate":
        if self.fecha_hora_fin <= self.fecha_hora_inicio:
            raise ValueError("fecha_hora_fin debe ser posterior a fecha_hora_inicio.")
        return self


class BloqueoAgendaResponse(BaseModel):
    id_bloqueo: UUID
    id_profesional: UUID
    fecha_hora_inicio: datetime
    fecha_hora_fin: datetime
    motivo: str
    creado_por: UUID | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Pacientes (+ Agregar Paciente) ---


class PacienteCreate(BaseModel):
    dni: str = Field(..., min_length=6, max_length=20)
    nombre_completo: str = Field(..., min_length=2, max_length=200)
    telefono_whatsapp: str = Field(..., min_length=6, max_length=40)
    email: str | None = Field(default=None, max_length=255)
    obra_social_prepaga: str | None = Field(default=None, max_length=120)
    nro_afiliado: str | None = Field(default=None, max_length=80)

    @field_validator("dni")
    @classmethod
    def clean_dni(cls, value: str) -> str:
        digits = "".join(ch for ch in value if ch.isdigit())
        if len(digits) < 6:
            raise ValueError("DNI inválido: debe contener al menos 6 dígitos.")
        return digits

    @field_validator("nombre_completo", "telefono_whatsapp")
    @classmethod
    def strip_required(cls, value: str) -> str:
        return value.strip()


class PacienteUpdate(BaseModel):
    nombre_completo: str | None = Field(default=None, min_length=2, max_length=200)
    telefono_whatsapp: str | None = Field(default=None, min_length=6, max_length=40)
    email: str | None = Field(default=None, max_length=255)
    obra_social_prepaga: str | None = Field(default=None, max_length=120)
    nro_afiliado: str | None = Field(default=None, max_length=80)


class PacienteResponse(BaseModel):
    id_paciente: UUID
    dni: str
    nombre_completo: str
    telefono_whatsapp: str
    email: str | None = None
    obra_social_prepaga: str | None = None
    nro_afiliado: str | None = None
    fecha_alta: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# --- Disponibilidad Anónima y Turnos (RF-02, RN-01, RN-02, CA-01) ---


class SlotDisponibleResponse(BaseModel):
    id_profesional: UUID
    profesional_nombre: str
    id_especialidad: UUID
    especialidad: str
    fecha_hora_inicio: datetime
    duracion_minutos: int


class CalendarDaySummary(BaseModel):
    fecha: date
    turnos_ocupados: int = 0
    turnos_totales: int = 0
    slots_libres: int = 0
    tiene_agenda: bool = False
    bloqueado: bool = False
    horario_especial: bool = False


class CalendarMonthSummaryResponse(BaseModel):
    year: int
    month: int
    days: list[CalendarDaySummary]


class PublicCalendarDaySummary(BaseModel):
    fecha: date
    slots_libres: int = 0
    tiene_agenda: bool = False


class PublicCalendarMonthSummaryResponse(BaseModel):
    year: int
    month: int
    days: list[PublicCalendarDaySummary]


class PublicHoldRequest(BaseModel):
    dni: str = Field(..., min_length=6, max_length=20)
    nombre_completo: str = Field(..., min_length=2, max_length=200)
    telefono_whatsapp: str = Field(..., min_length=6, max_length=40)
    email: str | None = Field(default=None, max_length=255)
    obra_social_prepaga: str | None = Field(default=None, max_length=120)
    nro_afiliado: str | None = Field(default=None, max_length=80)
    id_profesional: UUID
    id_especialidad: UUID | None = None
    fecha_hora_inicio: datetime
    canal_origen: Literal["WEB", "WHATSAPP"] = "WEB"

    @field_validator("dni")
    @classmethod
    def clean_dni(cls, value: str) -> str:
        digits = "".join(ch for ch in value if ch.isdigit())
        if len(digits) < 6:
            raise ValueError("DNI inválido.")
        return digits


class PublicConfirmHoldRequest(BaseModel):
    dni: str = Field(..., min_length=6, max_length=20)
    observaciones: str | None = Field(default=None, max_length=500)

    @field_validator("dni")
    @classmethod
    def clean_dni(cls, value: str) -> str:
        return "".join(ch for ch in value if ch.isdigit())


class PublicCancelRequest(BaseModel):
    dni: str = Field(..., min_length=6, max_length=20)
    motivo: str | None = Field(default=None, max_length=300)

    @field_validator("dni")
    @classmethod
    def clean_dni(cls, value: str) -> str:
        return "".join(ch for ch in value if ch.isdigit())


class PublicCancelResponse(BaseModel):
    cancelled_automatically: bool
    estado: str
    handoff_created: bool = False
    handoff_session_id: UUID | None = None
    detail: str


class InternalAppointmentCreate(BaseModel):
    id_paciente: UUID
    id_profesional: UUID
    id_especialidad: UUID | None = None
    fecha_hora_inicio: datetime
    duracion_minutos: int = Field(default=30, ge=5, le=240)
    es_sobreturno: bool = False
    estado_inicial: Literal["RESERVADO", "CONFIRMADO"] = "RESERVADO"
    observaciones: str | None = Field(default=None, max_length=500)


class AppointmentTransitionRequest(BaseModel):
    nuevo_estado: EstadoTurno
    observaciones: str | None = Field(default=None, max_length=500)


class TurnoResponse(BaseModel):
    id_turno: UUID
    id_paciente: UUID
    paciente_dni: str
    paciente_nombre: str
    id_profesional: UUID
    profesional_nombre: str
    id_especialidad: UUID | None = None
    especialidad_nombre: str | None = None
    fecha_hora_inicio: datetime
    duracion_minutos: int
    es_sobreturno: bool
    canal_origen: CanalOrigen
    estado: EstadoTurno
    hora_llegada_sala: datetime | None = None
    bloqueo_expira_en: datetime | None = None
    observaciones: str | None = None
    created_at: datetime
    updated_at: datetime


class WaitingRoomEntryResponse(BaseModel):
    id_turno: UUID
    id_paciente: UUID
    paciente_dni: str
    paciente_nombre: str
    obra_social_prepaga: str | None = None
    id_profesional: UUID
    profesional_nombre: str
    especialidad_nombre: str | None = None
    fecha_hora_inicio: datetime
    es_sobreturno: bool
    estado: EstadoTurno
    hora_llegada_sala: datetime | None = None
    minutos_espera: int


class WaitingRoomResponse(BaseModel):
    fecha: date
    en_sala_de_espera: list[WaitingRoomEntryResponse]
    en_atencion: list[WaitingRoomEntryResponse]


# --- Cancelar Jornada por Imprevisto (H-03) ---


class CancelDayRequest(BaseModel):
    id_profesional: UUID
    fecha: date
    motivo: str = Field(..., min_length=4, max_length=255)


class CancelDayNotificationItem(BaseModel):
    id_turno: UUID
    id_paciente: UUID
    paciente_nombre: str
    telefono_whatsapp: str
    handoff_session_id: UUID
    mensaje_whatsapp_enviado: str


class CancelDayResponse(BaseModel):
    id_profesional: UUID
    profesional_nombre: str
    fecha: date
    id_bloqueo_creado: UUID
    turnos_afectados: int
    notificaciones_prioritarias: list[CancelDayNotificationItem]


# --- Orquestador Híbrido WhatsApp, Handoff y Recordatorios (Fase 5 — RF-03, RF-04, RN-04, RN-06) ---


class WhatsAppSimulatorMessageRequest(BaseModel):
    telefono_whatsapp: str = Field(..., min_length=6, max_length=40)
    mensaje: str = Field(..., min_length=1, max_length=1000)
    reset_session: bool = False


class WhatsAppOrchestratorResponse(BaseModel):
    id_sesion: UUID
    telefono_whatsapp: str
    modo_operacion: ModoOperacionWA
    motor_configurado: MotorBotWA
    modo_actual: ModoSesionWA
    estado_ticket: EstadoTicketWA
    paciente_identificado: bool
    paciente_nombre: str | None = None
    respuesta: str
    quick_options: list[str] = Field(default_factory=list)
    handoff_triggered: bool = False
    guardrail_triggered: bool = False
    fallback_triggered: bool = False
    llm_usage: dict[str, Any] | None = None


class HandoffTicketResponse(BaseModel):
    id_sesion: UUID
    id_paciente: UUID | None = None
    paciente_dni: str | None = None
    paciente_nombre: str | None = None
    telefono_whatsapp: str
    modo_actual: ModoSesionWA
    estado_ticket: EstadoTicketWA
    es_alerta_cancelacion_tardia: bool
    id_recepcionista_asignado: UUID | None = None
    recepcionista_nombre: str | None = None
    resumen_contexto: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class HandoffReplyRequest(BaseModel):
    mensaje: str = Field(..., min_length=1, max_length=1000)


class HandoffResolveRequest(BaseModel):
    nota_resolucion: str | None = Field(default=None, max_length=500)


class ReminderDispatchItem(BaseModel):
    id_turno: UUID
    id_paciente: UUID
    paciente_nombre: str
    telefono_whatsapp: str
    fecha_hora_inicio: datetime
    mensaje: str
    enviado_meta_api: bool


class ReminderDispatchResponse(BaseModel):
    horas_recordatorio_wa: int
    total_enviados: int
    recordatorios: list[ReminderDispatchItem]

