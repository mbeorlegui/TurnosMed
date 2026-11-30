from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.domains.scheduling_whatsapp.schemas import (
    AgendaCreate,
    AgendaResponse,
    AgendaUpdate,
    AppointmentTransitionRequest,
    BloqueoAgendaCreate,
    BloqueoAgendaResponse,
    CancelDayRequest,
    CancelDayResponse,
    EspecialidadCreate,
    EspecialidadResponse,
    EspecialidadUpdate,
    InternalAppointmentCreate,
    PacienteCreate,
    PacienteResponse,
    PacienteUpdate,
    ProfesionalPublicResponse,
    PublicCancelRequest,
    PublicCancelResponse,
    PublicConfirmHoldRequest,
    PublicHoldRequest,
    SchedulingDomainStatusResponse,
    SlotDisponibleResponse,
    TurnoResponse,
    WaitingRoomResponse,
)
from app.domains.scheduling_whatsapp.service import (
    cancel_professional_day,
    cancel_public_appointment,
    compute_available_slots,
    confirm_public_attendance,
    confirm_public_hold,
    create_block,
    create_internal_appointment,
    create_patient,
    create_public_hold,
    create_schedule,
    create_specialty,
    delete_block,
    delete_schedule,
    get_domain_status,
    get_patient,
    get_waiting_room,
    list_appointments,
    list_blocks,
    list_patients,
    list_public_professionals,
    list_schedules,
    list_specialties,
    release_expired_holds,
    transition_appointment,
    update_patient,
    update_schedule,
    update_specialty,
)
from app.domains.security_admin.dependencies import (
    AdminUser,
    DbSession,
    OperationalAgendaUser,
)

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
def operational_delete_block(block_id: UUID, _: OperationalAgendaUser, db: DbSession) -> Response:
    delete_block(db, block_id)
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
