from datetime import date
import hmac
import json
from threading import Lock
import time
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import desc, select

from app.core.config import get_settings
from app.domains.scheduling_whatsapp.models import Paciente, SesionWhatsAppHandoff
from app.domains.scheduling_whatsapp.schemas import (
    AgendaCreate,
    AgendaExcepcionBatchRequest,
    AgendaExcepcionResponse,
    AgendaResponse,
    AgendaUpdate,
    AppointmentTransitionRequest,
    BloqueoAgendaCreate,
    BloqueoAgendaResponse,
    CalendarMonthSummaryResponse,
    CancelDayRequest,
    CancelDayResponse,
    EspecialidadCreate,
    EspecialidadResponse,
    EspecialidadUpdate,
    HandoffReplyRequest,
    HandoffResolveRequest,
    HandoffTicketResponse,
    InternalAppointmentCreate,
    MyGeneralScheduleApplyRequest,
    MyScheduleCreate,
    PacienteCreate,
    PacienteResponse,
    PacienteUpdate,
    ProfesionalPublicResponse,
    PublicCalendarMonthSummaryResponse,
    PublicCancelRequest,
    PublicCancelResponse,
    PublicConfirmHoldRequest,
    PublicHoldRequest,
    ReminderDispatchResponse,
    SchedulingDomainStatusResponse,
    SlotDisponibleResponse,
    TurnoResponse,
    WaitingRoomResponse,
    WhatsAppOrchestratorResponse,
    WhatsAppSimulatorMessageRequest,
)
from app.domains.scheduling_whatsapp.service import (
    apply_my_general_schedule,
    cancel_professional_day,
    cancel_public_appointment,
    compute_available_slots,
    compute_operational_calendar_summary,
    compute_public_calendar_summary,
    confirm_public_attendance,
    confirm_public_hold,
    create_block,
    create_internal_appointment,
    create_my_schedule,
    create_patient,
    create_public_hold,
    create_schedule,
    create_specialty,
    delete_block,
    delete_my_schedule,
    delete_my_schedule_override,
    delete_schedule,
    get_domain_status,
    get_patient,
    get_waiting_room,
    list_appointments,
    list_blocks,
    list_my_schedule_overrides,
    list_patients,
    list_public_professionals,
    list_schedules,
    list_specialties,
    release_expired_holds,
    transition_appointment,
    update_my_schedule,
    update_patient,
    update_schedule,
    update_specialty,
    upsert_my_schedule_overrides,
)
from app.domains.scheduling_whatsapp.whatsapp_orchestrator import (
    dispatch_upcoming_reminders,
    list_handoff_tickets,
    normalize_whatsapp_phone,
    process_incoming_whatsapp_message,
    reply_handoff_ticket,
    resolve_handoff_ticket,
    send_meta_whatsapp_text,
    take_handoff_ticket,
    verify_meta_webhook_signature,
)
from app.domains.security_admin.dependencies import (
    AdminUser,
    DbSession,
    HandoffUser,
    HCEWriteUser as MedicoUser,
    OperationalAgendaUser,
)
from app.domains.security_admin.models import UsuarioInterno

TAG_SCHEDULING = "Dominio 2 · Turnos y WhatsApp (scheduling_whatsapp)"
TAG_ADMIN = "Dominio 1 · Seguridad y Admin (security_admin)"

router = APIRouter()


@router.get(
    "/api/v1/scheduling/status",
    response_model=SchedulingDomainStatusResponse,
    tags=[TAG_SCHEDULING],
    summary="Estado estructural del dominio scheduling_whatsapp",
)
def scheduling_domain_status() -> SchedulingDomainStatusResponse:
    return get_domain_status()


# --- 1. Configuración de Especialidades y Agendas Base (Exclusivo ADMIN — RF-01, sin datos de pacientes) ---


@router.get(
    "/api/v1/admin/specialties",
    response_model=list[EspecialidadResponse],
    tags=[TAG_ADMIN],
    summary="Listar especialidades médicas (exclusivo ADMIN)",
)
def admin_list_specialties(_: AdminUser, db: DbSession) -> list[EspecialidadResponse]:
    return [EspecialidadResponse.model_validate(e) for e in list_specialties(db)]


@router.post(
    "/api/v1/admin/specialties",
    response_model=EspecialidadResponse,
    status_code=status.HTTP_201_CREATED,
    tags=[TAG_ADMIN],
    summary="Crear especialidad médica (exclusivo ADMIN)",
)
def admin_create_specialty(
    payload: EspecialidadCreate, actor: AdminUser, db: DbSession
) -> EspecialidadResponse:
    return EspecialidadResponse.model_validate(create_specialty(db, payload, actor))


@router.patch(
    "/api/v1/admin/specialties/{specialty_id}",
    response_model=EspecialidadResponse,
    tags=[TAG_ADMIN],
    summary="Actualizar especialidad médica (exclusivo ADMIN)",
)
def admin_update_specialty(
    specialty_id: UUID, payload: EspecialidadUpdate, actor: AdminUser, db: DbSession
) -> EspecialidadResponse:
    return EspecialidadResponse.model_validate(update_specialty(db, specialty_id, payload, actor))


@router.get(
    "/api/v1/admin/schedules",
    response_model=list[AgendaResponse],
    tags=[TAG_ADMIN],
    summary="Listar franjas horarias base por profesional (exclusivo ADMIN)",
)
def admin_list_schedules(
    _: AdminUser,
    db: DbSession,
    id_profesional: Annotated[UUID | None, Query()] = None,
) -> list[AgendaResponse]:
    return list_schedules(db, professional_id=id_profesional)


@router.post(
    "/api/v1/admin/schedules",
    response_model=AgendaResponse,
    status_code=status.HTTP_201_CREATED,
    tags=[TAG_ADMIN],
    summary="Configurar franja horaria base para un médico (exclusivo ADMIN — RF-01)",
)
def admin_create_schedule(payload: AgendaCreate, actor: AdminUser, db: DbSession) -> AgendaResponse:
    return create_schedule(db, payload, actor)


@router.patch(
    "/api/v1/admin/schedules/{agenda_id}",
    response_model=AgendaResponse,
    tags=[TAG_ADMIN],
    summary="Editar franja horaria base (exclusivo ADMIN)",
)
def admin_update_schedule(
    agenda_id: UUID, payload: AgendaUpdate, actor: AdminUser, db: DbSession
) -> AgendaResponse:
    return update_schedule(db, agenda_id, payload, actor)


@router.delete(
    "/api/v1/admin/schedules/{agenda_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=[TAG_ADMIN],
    summary="Eliminar franja horaria base (exclusivo ADMIN)",
)
def admin_delete_schedule(agenda_id: UUID, actor: AdminUser, db: DbSession) -> Response:
    delete_schedule(db, agenda_id, actor)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 2. Portal Público de Reserva Web (Grilla Anónima + TTL 5m RN-02 + Cancelación RN-06) ---


@router.get(
    "/api/v1/public/specialties",
    response_model=list[EspecialidadResponse],
    tags=[TAG_SCHEDULING],
    summary="Listar especialidades activas (Portal Web Público)",
)
def public_list_specialties(db: DbSession) -> list[EspecialidadResponse]:
    return [EspecialidadResponse.model_validate(e) for e in list_specialties(db, only_active=True)]


@router.get(
    "/api/v1/public/professionals",
    response_model=list[ProfesionalPublicResponse],
    tags=[TAG_SCHEDULING],
    summary="Listar médicos activos con matrícula y especialidades (Portal Web Público)",
)
def public_list_professionals(
    db: DbSession,
    id_especialidad: Annotated[UUID | None, Query()] = None,
) -> list[ProfesionalPublicResponse]:
    return list_public_professionals(db, specialty_id=id_especialidad)


@router.get(
    "/api/v1/public/availability",
    response_model=list[SlotDisponibleResponse],
    tags=[TAG_SCHEDULING],
    summary="Grilla horaria anónima disponible (libera automáticamente holds TTL 5m expirados)",
)
def public_availability(
    db: DbSession,
    fecha_desde: Annotated[date, Query()],
    fecha_hasta: Annotated[date | None, Query()] = None,
    id_profesional: Annotated[UUID | None, Query()] = None,
    id_especialidad: Annotated[UUID | None, Query()] = None,
    max_slots: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[SlotDisponibleResponse]:
    return compute_available_slots(
        db,
        professional_id=id_profesional,
        specialty_id=id_especialidad,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        max_slots=max_slots,
    )


@router.get(
    "/api/v1/public/availability/calendar",
    response_model=PublicCalendarMonthSummaryResponse,
    tags=[TAG_SCHEDULING],
    summary="Resumen mensual anónimo de días con horarios libres (Portal Web Público)",
)
def public_availability_calendar(
    db: DbSession,
    year: Annotated[int, Query(ge=2020, le=2100)],
    month: Annotated[int, Query(ge=1, le=12)],
    id_profesional: Annotated[UUID | None, Query()] = None,
    id_especialidad: Annotated[UUID | None, Query()] = None,
) -> PublicCalendarMonthSummaryResponse:
    return compute_public_calendar_summary(
        db,
        year=year,
        month=month,
        professional_id=id_profesional,
        specialty_id=id_especialidad,
    )


@router.post(
    "/api/v1/public/appointments/hold",
    response_model=TurnoResponse,
    status_code=status.HTTP_201_CREATED,
    tags=[TAG_SCHEDULING],
    summary="Bloqueo temporal atómico de 5 min (SOLICITADO — RN-02 / CA-01; sin sobreturnos RN-01)",
)
def public_hold_slot(payload: PublicHoldRequest, db: DbSession) -> TurnoResponse:
    return create_public_hold(db, payload)


@router.post(
    "/api/v1/public/appointments/{turno_id}/confirm-hold",
    response_model=TurnoResponse,
    tags=[TAG_SCHEDULING],
    summary="Confirmar reserva dentro del TTL de 5 min (SOLICITADO -> RESERVADO)",
)
def public_confirm_hold(
    turno_id: UUID, payload: PublicConfirmHoldRequest, db: DbSession
) -> TurnoResponse:
    return confirm_public_hold(db, turno_id, payload)


@router.post(
    "/api/v1/public/appointments/{turno_id}/confirm-attendance",
    response_model=TurnoResponse,
    tags=[TAG_SCHEDULING],
    summary="Confirmar asistencia del paciente (RESERVADO -> CONFIRMADO)",
)
def public_confirm_attendance(
    turno_id: UUID, payload: PublicConfirmHoldRequest, db: DbSession
) -> TurnoResponse:
    return confirm_public_attendance(db, turno_id, payload)


@router.post(
    "/api/v1/public/appointments/{turno_id}/cancel",
    response_model=PublicCancelResponse,
    tags=[TAG_SCHEDULING],
    summary="Cancelar turno desde Portal Web/Bot aplicando ventana límite RN-06 (o derivar a Recepción)",
)
def public_cancel(
    turno_id: UUID, payload: PublicCancelRequest, db: DbSession
) -> PublicCancelResponse:
    return cancel_public_appointment(db, turno_id, payload)


# --- 3. Padrón y Alta Rápida de Pacientes (RECEPCIONISTA / MEDICO; ADMIN -> 403) ---


@router.get(
    "/api/v1/patients",
    response_model=list[PacienteResponse],
    tags=[TAG_SCHEDULING],
    summary="Buscar pacientes por DNI indexado o nombre (Recepción / Médico)",
)
def operational_list_patients(
    _: OperationalAgendaUser,
    db: DbSession,
    dni: Annotated[str | None, Query(max_length=20)] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[PacienteResponse]:
    return [PacienteResponse.model_validate(p) for p in list_patients(db, dni=dni, q=q, limit=limit)]


@router.post(
    "/api/v1/patients",
    response_model=PacienteResponse,
    status_code=status.HTTP_201_CREATED,
    tags=[TAG_SCHEDULING],
    summary="Alta rápida de paciente (+ Agregar Paciente — Recepción / Médico)",
)
def operational_create_patient(
    payload: PacienteCreate, _: OperationalAgendaUser, db: DbSession
) -> PacienteResponse:
    return PacienteResponse.model_validate(create_patient(db, payload))


@router.get(
    "/api/v1/patients/{patient_id}",
    response_model=PacienteResponse,
    tags=[TAG_SCHEDULING],
    summary="Obtener ficha administrativa de un paciente (Recepción / Médico)",
)
def operational_get_patient(
    patient_id: UUID, _: OperationalAgendaUser, db: DbSession
) -> PacienteResponse:
    return PacienteResponse.model_validate(get_patient(db, patient_id))


@router.patch(
    "/api/v1/patients/{patient_id}",
    response_model=PacienteResponse,
    tags=[TAG_SCHEDULING],
    summary="Actualizar ficha administrativa de un paciente (Recepción / Médico)",
)
def operational_update_patient(
    patient_id: UUID, payload: PacienteUpdate, _: OperationalAgendaUser, db: DbSession
) -> PacienteResponse:
    return PacienteResponse.model_validate(update_patient(db, patient_id, payload))


# --- 4. Agenda Operativa, Bloqueos, Turnos, Sobreturnos (RN-01) y Cancelación de Jornada (H-03) ---


@router.get(
    "/api/v1/scheduling/calendar-summary",
    response_model=CalendarMonthSummaryResponse,
    tags=[TAG_SCHEDULING],
    summary="Resumen mensual de turnos ocupados, libres y bloqueos por día (Recepción / Médico; ADMIN -> 403)",
)
def operational_calendar_summary(
    actor: OperationalAgendaUser,
    db: DbSession,
    year: Annotated[int, Query(ge=2020, le=2100)],
    month: Annotated[int, Query(ge=1, le=12)],
    id_profesional: Annotated[UUID | None, Query()] = None,
    id_especialidad: Annotated[UUID | None, Query()] = None,
) -> CalendarMonthSummaryResponse:
    return compute_operational_calendar_summary(
        db,
        year=year,
        month=month,
        actor=actor,
        professional_id=id_profesional,
        specialty_id=id_especialidad,
    )


@router.get(
    "/api/v1/scheduling/my-schedules",
    response_model=list[AgendaResponse],
    tags=[TAG_SCHEDULING],
    summary="Listar mis franjas horarias semanales generales (exclusivo MEDICO)",
)
def medico_list_my_schedules(actor: MedicoUser, db: DbSession) -> list[AgendaResponse]:
    return list_schedules(db, professional_id=actor.id_usuario)


@router.post(
    "/api/v1/scheduling/my-schedules",
    response_model=AgendaResponse,
    status_code=status.HTTP_201_CREATED,
    tags=[TAG_SCHEDULING],
    summary="Agregar una franja horaria semanal a mi agenda (exclusivo MEDICO)",
)
def medico_create_my_schedule(
    payload: MyScheduleCreate, actor: MedicoUser, db: DbSession
) -> AgendaResponse:
    return create_my_schedule(db, payload, actor)


@router.put(
    "/api/v1/scheduling/my-schedules/general",
    response_model=list[AgendaResponse],
    tags=[TAG_SCHEDULING],
    summary="Configurar horario semanal general para los días seleccionados (exclusivo MEDICO)",
)
def medico_apply_general_schedule(
    payload: MyGeneralScheduleApplyRequest, actor: MedicoUser, db: DbSession
) -> list[AgendaResponse]:
    return apply_my_general_schedule(db, payload, actor)


@router.patch(
    "/api/v1/scheduling/my-schedules/{agenda_id}",
    response_model=AgendaResponse,
    tags=[TAG_SCHEDULING],
    summary="Editar una franja horaria semanal propia (exclusivo MEDICO)",
)
def medico_update_my_schedule(
    agenda_id: UUID, payload: AgendaUpdate, actor: MedicoUser, db: DbSession
) -> AgendaResponse:
    return update_my_schedule(db, agenda_id, payload, actor)


@router.delete(
    "/api/v1/scheduling/my-schedules/{agenda_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=[TAG_SCHEDULING],
    summary="Eliminar una franja horaria semanal propia (exclusivo MEDICO)",
)
def medico_delete_my_schedule(agenda_id: UUID, actor: MedicoUser, db: DbSession) -> Response:
    delete_my_schedule(db, agenda_id, actor)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/api/v1/scheduling/my-schedule-overrides",
    response_model=list[AgendaExcepcionResponse],
    tags=[TAG_SCHEDULING],
    summary="Listar mis excepciones de horario por fecha específica (exclusivo MEDICO)",
)
def medico_list_my_overrides(
    actor: MedicoUser,
    db: DbSession,
    fecha_desde: Annotated[date | None, Query()] = None,
    fecha_hasta: Annotated[date | None, Query()] = None,
) -> list[AgendaExcepcionResponse]:
    return list_my_schedule_overrides(db, actor, fecha_desde=fecha_desde, fecha_hasta=fecha_hasta)


@router.post(
    "/api/v1/scheduling/my-schedule-overrides",
    response_model=list[AgendaExcepcionResponse],
    status_code=status.HTTP_201_CREATED,
    tags=[TAG_SCHEDULING],
    summary="Configurar horario especial para un día o extenderlo a días siguientes (exclusivo MEDICO)",
)
def medico_upsert_my_overrides(
    payload: AgendaExcepcionBatchRequest, actor: MedicoUser, db: DbSession
) -> list[AgendaExcepcionResponse]:
    return upsert_my_schedule_overrides(db, payload, actor)


@router.delete(
    "/api/v1/scheduling/my-schedule-overrides/{override_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=[TAG_SCHEDULING],
    summary="Eliminar una excepción de horario por fecha y restaurar horario general (exclusivo MEDICO)",
)
def medico_delete_my_override(override_id: UUID, actor: MedicoUser, db: DbSession) -> Response:
    delete_my_schedule_override(db, override_id, actor)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/api/v1/scheduling/blocks",
    response_model=list[BloqueoAgendaResponse],
    tags=[TAG_SCHEDULING],
    summary="Listar bloqueos de agenda (Recepción / Médico)",
)
def operational_list_blocks(
    _: OperationalAgendaUser,
    db: DbSession,
    id_profesional: Annotated[UUID | None, Query()] = None,
) -> list[BloqueoAgendaResponse]:
    return [BloqueoAgendaResponse.model_validate(b) for b in list_blocks(db, professional_id=id_profesional)]


@router.post(
    "/api/v1/scheduling/blocks",
    response_model=BloqueoAgendaResponse,
    status_code=status.HTTP_201_CREATED,
    tags=[TAG_SCHEDULING],
    summary="Registrar bloqueo puntual o vacaciones en agenda (RF-01)",
)
def operational_create_block(
    payload: BloqueoAgendaCreate, actor: OperationalAgendaUser, db: DbSession
) -> BloqueoAgendaResponse:
    return BloqueoAgendaResponse.model_validate(create_block(db, payload, actor))


@router.delete(
    "/api/v1/scheduling/blocks/{block_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=[TAG_SCHEDULING],
    summary="Eliminar bloqueo de agenda",
)
def operational_delete_block(block_id: UUID, actor: OperationalAgendaUser, db: DbSession) -> Response:
    delete_block(db, block_id, actor=actor)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/api/v1/scheduling/release-expired-holds",
    tags=[TAG_SCHEDULING],
    summary="Liberar manualmente holds SOLICITADO cuyo TTL de 5 min expiró (RN-02)",
)
def operational_release_holds(_: OperationalAgendaUser, db: DbSession) -> dict[str, int]:
    released = release_expired_holds(db, commit=True)
    return {"holds_liberados": released}


@router.post(
    "/api/v1/scheduling/cancel-day",
    response_model=CancelDayResponse,
    tags=[TAG_SCHEDULING],
    summary="Cancelar Jornada por Imprevisto (H-03): bloquea día, pasa a REPROGRAMACION_PENDIENTE y notifica WA",
)
def operational_cancel_day(
    payload: CancelDayRequest, actor: OperationalAgendaUser, db: DbSession
) -> CancelDayResponse:
    return cancel_professional_day(db, payload, actor)


@router.get(
    "/api/v1/appointments",
    response_model=list[TurnoResponse],
    tags=[TAG_SCHEDULING],
    summary="Agenda diaria y control de turnos sincronizada en vivo (Recepción / Médico)",
)
def operational_list_appointments(
    _: OperationalAgendaUser,
    db: DbSession,
    fecha: Annotated[date | None, Query()] = None,
    id_profesional: Annotated[UUID | None, Query()] = None,
    estado: Annotated[str | None, Query(max_length=30)] = None,
    id_paciente: Annotated[UUID | None, Query()] = None,
) -> list[TurnoResponse]:
    return list_appointments(
        db,
        fecha=fecha,
        professional_id=id_profesional,
        estado=estado,
        patient_id=id_paciente,
    )


@router.post(
    "/api/v1/appointments",
    response_model=TurnoResponse,
    status_code=status.HTTP_201_CREATED,
    tags=[TAG_SCHEDULING],
    summary="Asignar turno o sobreturno exclusivo (RN-01 — Recepción / Médico)",
)
def operational_create_appointment(
    payload: InternalAppointmentCreate, actor: OperationalAgendaUser, db: DbSession
) -> TurnoResponse:
    return create_internal_appointment(db, payload, actor)


@router.post(
    "/api/v1/appointments/{turno_id}/transition",
    response_model=TurnoResponse,
    tags=[TAG_SCHEDULING],
    summary="Transicionar estado del turno validando máquina de 9 estados (Design.md §6.1)",
)
def operational_transition_appointment(
    turno_id: UUID,
    payload: AppointmentTransitionRequest,
    actor: OperationalAgendaUser,
    db: DbSession,
) -> TurnoResponse:
    return transition_appointment(
        db,
        turno_id=turno_id,
        nuevo_estado=payload.nuevo_estado,
        actor=actor,
        observaciones=payload.observaciones,
    )


# --- 5. Sala de Espera en Vivo (RF-05 — Recepción / Médico; ADMIN -> 403) ---


@router.get(
    "/api/v1/waiting-room",
    response_model=WaitingRoomResponse,
    tags=[TAG_SCHEDULING],
    summary="Sala de Espera en vivo (EN_SALA_DE_ESPERA + EN_ATENCION con tiempo de espera)",
)
def operational_waiting_room(
    _: OperationalAgendaUser,
    db: DbSession,
    fecha: Annotated[date | None, Query()] = None,
    id_profesional: Annotated[UUID | None, Query()] = None,
) -> WaitingRoomResponse:
    return get_waiting_room(db, fecha=fecha, professional_id=id_profesional)


@router.post(
    "/api/v1/waiting-room/{turno_id}/check-in",
    response_model=TurnoResponse,
    tags=[TAG_SCHEDULING],
    summary="Registrar llegada del paciente a Sala de Espera (fija hora_llegada_sala — RF-05)",
)
def waiting_room_check_in(
    turno_id: UUID, actor: OperationalAgendaUser, db: DbSession
) -> TurnoResponse:
    return transition_appointment(db, turno_id=turno_id, nuevo_estado="EN_SALA_DE_ESPERA", actor=actor)


@router.post(
    "/api/v1/waiting-room/{turno_id}/call",
    response_model=TurnoResponse,
    tags=[TAG_SCHEDULING],
    summary="Llamar paciente a consultorio (EN_SALA_DE_ESPERA -> EN_ATENCION)",
)
def waiting_room_call(
    turno_id: UUID, actor: OperationalAgendaUser, db: DbSession
) -> TurnoResponse:
    return transition_appointment(db, turno_id=turno_id, nuevo_estado="EN_ATENCION", actor=actor)


@router.post(
    "/api/v1/waiting-room/{turno_id}/no-show",
    response_model=TurnoResponse,
    tags=[TAG_SCHEDULING],
    summary="Marcar ausente / retiro de Sala de Espera (AUSENTE)",
)
def waiting_room_no_show(
    turno_id: UUID, actor: OperationalAgendaUser, db: DbSession
) -> TurnoResponse:
    return transition_appointment(db, turno_id=turno_id, nuevo_estado="AUSENTE", actor=actor)


@router.post(
    "/api/v1/waiting-room/{turno_id}/finish",
    response_model=TurnoResponse,
    tags=[TAG_SCHEDULING],
    summary="Finalizar consulta (EN_ATENCION -> FINALIZADO, exclusivo MEDICO)",
)
def waiting_room_finish(
    turno_id: UUID, actor: OperationalAgendaUser, db: DbSession
) -> TurnoResponse:
    return transition_appointment(db, turno_id=turno_id, nuevo_estado="FINALIZADO", actor=actor)


# --- 6. Bandeja de Derivaciones WhatsApp (Handoff — Exclusivo RECEPCIONISTA, Design.md §2 & §10.1) ---


@router.get(
    "/api/v1/handoff/tickets",
    response_model=list[HandoffTicketResponse],
    tags=[TAG_SCHEDULING],
    summary="Bandeja de Derivaciones WhatsApp con ficha y chat pre-cargados (exclusivo RECEPCIONISTA)",
)
def handoff_list_tickets(
    _: HandoffUser,
    db: DbSession,
    estado_ticket: Annotated[str | None, Query(max_length=30)] = None,
) -> list[HandoffTicketResponse]:
    return list_handoff_tickets(db, estado_ticket=estado_ticket)


@router.post(
    "/api/v1/handoff/tickets/{session_id}/take",
    response_model=HandoffTicketResponse,
    tags=[TAG_SCHEDULING],
    summary="Tomar caso de la Bandeja Handoff (ABIERTO -> EN_ATENCION)",
)
def handoff_take_ticket(
    session_id: UUID, actor: HandoffUser, db: DbSession
) -> HandoffTicketResponse:
    return take_handoff_ticket(db, session_id, actor)


@router.post(
    "/api/v1/handoff/tickets/{session_id}/reply",
    response_model=HandoffTicketResponse,
    tags=[TAG_SCHEDULING],
    summary="Responder al paciente desde la Bandeja Handoff (persiste en chat y despacha vía Meta si está configurado)",
)
def handoff_reply_ticket(
    session_id: UUID, payload: HandoffReplyRequest, actor: HandoffUser, db: DbSession
) -> HandoffTicketResponse:
    return reply_handoff_ticket(db, session_id, mensaje=payload.mensaje, actor=actor)


@router.post(
    "/api/v1/handoff/tickets/{session_id}/resolve",
    response_model=HandoffTicketResponse,
    tags=[TAG_SCHEDULING],
    summary="Cerrar/resolver ticket de derivación WhatsApp (RESUELTO)",
)
def handoff_resolve_ticket(
    session_id: UUID, payload: HandoffResolveRequest, actor: HandoffUser, db: DbSession
) -> HandoffTicketResponse:
    return resolve_handoff_ticket(db, session_id, nota_resolucion=payload.nota_resolucion, actor=actor)


# --- 7. Simulador Interactivo WhatsApp, Webhook Meta Cloud API y Recordatorios (RF-03, RF-04, RN-04, RN-06) ---


def _require_demo_mode_for_simulator() -> None:
    if not get_settings().demo_mode:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El Simulador de WhatsApp está habilitado únicamente en DEMO_MODE (Ley 25.326).",
        )


def _mask_dni(dni: str | None) -> str | None:
    if not dni:
        return None
    digits = "".join(ch for ch in str(dni) if ch.isdigit())
    if len(digits) <= 3:
        return "***"
    return f"{'*' * (len(digits) - 3)}{digits[-3:]}"


@router.post(
    "/api/v1/whatsapp/simulator/message",
    response_model=WhatsAppOrchestratorResponse,
    tags=[TAG_SCHEDULING],
    summary="Enviar mensaje al Orquestador Híbrido WhatsApp (Simulador interactivo conmutado en vivo por ADMIN)",
)
def whatsapp_simulator_message(
    payload: WhatsAppSimulatorMessageRequest, db: DbSession
) -> WhatsAppOrchestratorResponse:
    _require_demo_mode_for_simulator()
    return process_incoming_whatsapp_message(
        db,
        telefono_whatsapp=payload.telefono_whatsapp,
        mensaje=payload.mensaje,
        reset_session=payload.reset_session,
    )


@router.get(
    "/api/v1/whatsapp/simulator/session",
    response_model=HandoffTicketResponse | None,
    tags=[TAG_SCHEDULING],
    summary="Consultar sesión activa e historial de chat del Simulador WhatsApp",
)
def whatsapp_simulator_session(
    db: DbSession,
    telefono_whatsapp: Annotated[str, Query(min_length=6, max_length=40)],
) -> HandoffTicketResponse | None:
    _require_demo_mode_for_simulator()
    norm_phone = normalize_whatsapp_phone(telefono_whatsapp)
    session = db.scalar(
        select(SesionWhatsAppHandoff)
        .where(SesionWhatsAppHandoff.telefono_whatsapp == norm_phone)
        .order_by(desc(SesionWhatsAppHandoff.updated_at))
    )
    if session is None:
        return None
    patient = db.get(Paciente, session.id_paciente) if session.id_paciente else None
    recep = (
        db.get(UsuarioInterno, session.id_recepcionista_asignado)
        if session.id_recepcionista_asignado
        else None
    )
    raw_dni = patient.dni if patient else session.resumen_contexto.get("dni")
    safe_ctx = dict(session.resumen_contexto or {})
    if "dni" in safe_ctx:
        safe_ctx["dni"] = _mask_dni(str(safe_ctx["dni"])) if safe_ctx["dni"] else None

    return HandoffTicketResponse(
        id_sesion=session.id_sesion,
        id_paciente=None,
        paciente_dni=_mask_dni(str(raw_dni)) if raw_dni else None,
        paciente_nombre=patient.nombre_completo if patient else safe_ctx.get("nombre"),
        telefono_whatsapp=session.telefono_whatsapp,
        modo_actual=session.modo_actual,  # type: ignore[arg-type]
        estado_ticket=session.estado_ticket,  # type: ignore[arg-type]
        es_alerta_cancelacion_tardia=session.es_alerta_cancelacion_tardia,
        id_recepcionista_asignado=session.id_recepcionista_asignado,
        recepcionista_nombre=recep.nombre_completo if recep else None,
        resumen_contexto=safe_ctx,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


MAX_WEBHOOK_BODY_BYTES = 1 * 1024 * 1024  # 1 MB cap for Meta WhatsApp webhooks (OWASP API4)
_PROCESSED_WAMID_LOCK = Lock()
_PROCESSED_WAMIDS: dict[str, float] = {}
_WAMID_TTL_SECONDS = 3600.0


def _claim_wamid(wamid: str | None) -> bool:
    """Return True if this Meta message ID has not been processed recently (anti-replay / idempotency)."""
    if not wamid:
        return True
    now_mono = time.monotonic()
    with _PROCESSED_WAMID_LOCK:
        if len(_PROCESSED_WAMIDS) > 2000:
            expired = [k for k, ts in _PROCESSED_WAMIDS.items() if now_mono - ts > _WAMID_TTL_SECONDS]
            for k in expired:
                del _PROCESSED_WAMIDS[k]
        if wamid in _PROCESSED_WAMIDS and now_mono - _PROCESSED_WAMIDS[wamid] <= _WAMID_TTL_SECONDS:
            return False
        _PROCESSED_WAMIDS[wamid] = now_mono
    return True


@router.get(
    "/api/v1/whatsapp/webhook",
    tags=[TAG_SCHEDULING],
    summary="Verificación de suscripción Meta WhatsApp Cloud API (hub.verify_token)",
)
def meta_whatsapp_webhook_verify(
    hub_mode: Annotated[str | None, Query(alias="hub.mode")] = None,
    hub_verify_token: Annotated[str | None, Query(alias="hub.verify_token")] = None,
    hub_challenge: Annotated[str | None, Query(alias="hub.challenge")] = None,
) -> PlainTextResponse:
    expected = get_settings().whatsapp_verify_token
    if (
        hub_mode == "subscribe"
        and expected
        and not expected.startswith("CHANGE_ME")
        and hub_verify_token is not None
        and hmac.compare_digest(hub_verify_token, expected)
        and hub_challenge
    ):
        return PlainTextResponse(content=hub_challenge, status_code=200)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Webhook verify_token inválido.")


@router.post(
    "/api/v1/whatsapp/webhook",
    tags=[TAG_SCHEDULING],
    summary="Webhook entrante Meta WhatsApp Cloud API con validación obligatoria de firma HMAC-SHA256",
)
async def meta_whatsapp_webhook_receive(
    request: Request,
    db: DbSession,
    x_hub_signature_256: Annotated[str | None, Header(alias="X-Hub-Signature-256")] = None,
) -> dict[str, Any]:
    chunks: list[bytes] = []
    total_bytes = 0
    async for chunk in request.stream():
        total_bytes += len(chunk)
        if total_bytes > MAX_WEBHOOK_BODY_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="El payload del webhook supera el tamaño máximo permitido (1 MB).",
            )
        chunks.append(chunk)
    raw_body = b"".join(chunks)

    if not verify_meta_webhook_signature(raw_body, x_hub_signature_256):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Firma X-Hub-Signature-256 inválida o faltante.",
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payload JSON inválido.") from exc

    processed: list[dict[str, Any]] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                wamid = str(msg.get("id", "")).strip() or None
                if not _claim_wamid(wamid):
                    continue
                sender_phone = str(msg.get("from", "")).strip()
                text_body = ""
                if msg.get("type") == "text":
                    text_body = str(msg.get("text", {}).get("body", ""))
                elif msg.get("type") == "interactive":
                    inter = msg.get("interactive", {})
                    text_body = str(
                        inter.get("button_reply", {}).get("title")
                        or inter.get("list_reply", {}).get("title")
                        or ""
                    )
                if not sender_phone or not text_body.strip():
                    continue
                orch = process_incoming_whatsapp_message(
                    db,
                    telefono_whatsapp=sender_phone,
                    mensaje=text_body,
                )
                outbound_sent = send_meta_whatsapp_text(sender_phone, orch.respuesta)
                processed.append(
                    {
                        "from": sender_phone,
                        "id_sesion": str(orch.id_sesion),
                        "modo_actual": orch.modo_actual,
                        "handoff_triggered": orch.handoff_triggered,
                        "outbound_sent": outbound_sent,
                    }
                )

    return {"status": "received", "processed_count": len(processed), "processed": processed}


@router.post(
    "/api/v1/whatsapp/reminders/dispatch",
    response_model=ReminderDispatchResponse,
    tags=[TAG_SCHEDULING],
    summary="Despachar recordatorios automáticos WhatsApp dentro de ventana configurable horas_recordatorio_wa (RF-04)",
)
def whatsapp_dispatch_reminders(
    actor: OperationalAgendaUser, db: DbSession
) -> ReminderDispatchResponse:
    return dispatch_upcoming_reminders(db, actor)
