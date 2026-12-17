"""Business services for `scheduling_whatsapp` (Phase 4: RF-01, RF-02, RF-05, RN-01, RN-02, RN-06, H-03).

CRITICAL ISOLATION INVARIANT (RN-04):
This module MUST NEVER import anything from `app.domains.clinical_hce`.
"""

import calendar
from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domains.scheduling_whatsapp.models import (
    AgendaDisponibilidad,
    AgendaExcepcionDia,
    BloqueoAgenda,
    Especialidad,
    Paciente,
    SesionWhatsAppHandoff,
    Turno,
)
from app.domains.scheduling_whatsapp.schemas import (
    AgendaCreate,
    AgendaExcepcionBatchRequest,
    AgendaExcepcionResponse,
    AgendaResponse,
    AgendaUpdate,
    BloqueoAgendaCreate,
    CalendarDaySummary,
    CalendarMonthSummaryResponse,
    CancelDayNotificationItem,
    CancelDayRequest,
    CancelDayResponse,
    EspecialidadCreate,
    EspecialidadResponse,
    EspecialidadUpdate,
    InternalAppointmentCreate,
    MyGeneralScheduleApplyRequest,
    MyScheduleCreate,
    PacienteCreate,
    PacienteUpdate,
    ProfesionalPublicResponse,
    PublicCalendarDaySummary,
    PublicCalendarMonthSummaryResponse,
    PublicCancelRequest,
    PublicCancelResponse,
    PublicConfirmHoldRequest,
    PublicHoldRequest,
    SchedulingDomainStatusResponse,
    SlotDisponibleResponse,
    TurnoResponse,
    WaitingRoomEntryResponse,
    WaitingRoomResponse,
)
from app.domains.security_admin.crypto import ARGENTINA_TZ
from app.domains.security_admin.models import UsuarioInterno
from app.domains.security_admin.service import get_or_create_parameters, record_audit_event

HOLD_TTL_MINUTES = 5
MAX_ACTIVE_PUBLIC_HOLDS_PER_DNI = 3

ACTIVE_OCCUPYING_STATES: tuple[str, ...] = (
    "SOLICITADO",
    "RESERVADO",
    "CONFIRMADO",
    "EN_SALA_DE_ESPERA",
    "EN_ATENCION",
    "FINALIZADO",
    "AUSENTE",
)

AFFECTED_BY_DAY_CANCEL_STATES: tuple[str, ...] = (
    "SOLICITADO",
    "RESERVADO",
    "CONFIRMADO",
    "EN_SALA_DE_ESPERA",
)

# Full 9-state lifecycle transition map (Design.md §6.1 + direct check-in from RESERVADO)
VALID_TRANSITIONS: dict[str, set[str]] = {
    "SOLICITADO": {"RESERVADO", "CANCELADO"},
    "RESERVADO": {"CONFIRMADO", "EN_SALA_DE_ESPERA", "CANCELADO", "REPROGRAMACION_PENDIENTE", "AUSENTE"},
    "CONFIRMADO": {"EN_SALA_DE_ESPERA", "CANCELADO", "REPROGRAMACION_PENDIENTE", "AUSENTE"},
    "EN_SALA_DE_ESPERA": {"EN_ATENCION", "AUSENTE", "CANCELADO"},
    "EN_ATENCION": {"FINALIZADO"},
    "FINALIZADO": set(),
    "CANCELADO": set(),
    "REPROGRAMACION_PENDIENTE": set(),
    "AUSENTE": set(),
}


def get_domain_status() -> SchedulingDomainStatusResponse:
    return SchedulingDomainStatusResponse(
        domain="scheduling_whatsapp",
        status="active",
        phase_ready="Fase 5 (Agendas, Turnos TTL 5m, Sala de Espera, H-03 + Orquestador Híbrido WA Reglas/LLM, Handoff y Recordatorios)",
        responsibilities=[
            "Agendas multiprofesionales, especialidades y bloqueos (RF-01)",
            "Reserva multicanal con bloqueo atómico TTL 5m (RN-02 / CA-01) y sobreturnos exclusivos (RN-01)",
            "Máquina de 9 estados, Sala de Espera en vivo (RF-05) y Cancelar Jornada por Imprevisto (H-03)",
            "Orquestador Híbrido WhatsApp (Reglas vs. LLM Groq/Ollama con RN-04, OWASP LLM01, RN-06, Handoff, Webhook Meta y Recordatorios RF-04)",
        ],
        trust_boundary="Aislado al 100% de clinical_hce; el LLM solo consulta grilla horaria anónima (RN-04).",
    )


def _ensure_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=ARGENTINA_TZ)
    return dt


def _day_bounds_ar(target_date: date) -> tuple[datetime, datetime]:
    start = datetime.combine(target_date, time(0, 0, 0), tzinfo=ARGENTINA_TZ)
    end = start + timedelta(days=1)
    return start, end


def _validate_active_medico(db: Session, professional_id: UUID) -> UsuarioInterno:
    prof = db.get(UsuarioInterno, professional_id)
    if prof is None or not prof.activo or prof.rol != "MEDICO" or not prof.numero_matricula:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profesional médico activo con matrícula válida no encontrado (RN-07).",
        )
    return prof


def _serialize_turno(
    turno: Turno,
    paciente: Paciente,
    profesional: UsuarioInterno,
    especialidad: Especialidad | None,
) -> TurnoResponse:
    return TurnoResponse(
        id_turno=turno.id_turno,
        id_paciente=turno.id_paciente,
        paciente_dni=paciente.dni,
        paciente_nombre=paciente.nombre_completo,
        id_profesional=turno.id_profesional,
        profesional_nombre=profesional.nombre_completo,
        id_especialidad=turno.id_especialidad,
        especialidad_nombre=especialidad.nombre if especialidad else None,
        fecha_hora_inicio=turno.fecha_hora_inicio,
        duracion_minutos=turno.duracion_minutos,
        es_sobreturno=turno.es_sobreturno,
        canal_origen=turno.canal_origen,  # type: ignore[arg-type]
        estado=turno.estado,  # type: ignore[arg-type]
        hora_llegada_sala=turno.hora_llegada_sala,
        bloqueo_expira_en=turno.bloqueo_expira_en,
        observaciones=turno.observaciones,
        created_at=turno.created_at,
        updated_at=turno.updated_at,
    )


def _load_turno_response(db: Session, turno: Turno) -> TurnoResponse:
    paciente = db.get(Paciente, turno.id_paciente)
    profesional = db.get(UsuarioInterno, turno.id_profesional)
    especialidad = db.get(Especialidad, turno.id_especialidad) if turno.id_especialidad else None
    assert paciente is not None and profesional is not None
    return _serialize_turno(turno, paciente, profesional, especialidad)


# --- 1. Especialidades y Agendas Base (RF-01) ---


def list_specialties(db: Session, *, only_active: bool = False) -> list[Especialidad]:
    stmt = select(Especialidad).order_by(Especialidad.nombre)
    if only_active:
        stmt = stmt.where(Especialidad.activa.is_(True))
    return list(db.scalars(stmt).all())


def create_specialty(db: Session, payload: EspecialidadCreate, actor: UsuarioInterno) -> Especialidad:
    esp = Especialidad(
        nombre=payload.nombre.strip(),
        descripcion=payload.descripcion.strip() if payload.descripcion else None,
        activa=True,
    )
    db.add(esp)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una especialidad con ese nombre.",
        ) from exc

    record_audit_event(
        db,
        accion="ADMIN_CREAR_ESPECIALIDAD",
        id_usuario=actor.id_usuario,
        metadata={"especialidad": esp.nombre},
    )
    db.refresh(esp)
    return esp


def update_specialty(
    db: Session, specialty_id: UUID, payload: EspecialidadUpdate, actor: UsuarioInterno
) -> Especialidad:
    esp = db.get(Especialidad, specialty_id)
    if esp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Especialidad no encontrada.")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(esp, k, v.strip() if isinstance(v, str) else v)

    db.add(esp)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Nombre de especialidad duplicado.") from exc

    record_audit_event(
        db,
        accion="ADMIN_ACTUALIZAR_ESPECIALIDAD",
        id_usuario=actor.id_usuario,
        metadata={"id_especialidad": str(specialty_id)},
    )
    db.refresh(esp)
    return esp


def list_public_professionals(
    db: Session, *, specialty_id: UUID | None = None
) -> list[ProfesionalPublicResponse]:
    agendas_stmt = (
        select(AgendaDisponibilidad, UsuarioInterno, Especialidad)
        .join(UsuarioInterno, AgendaDisponibilidad.id_profesional == UsuarioInterno.id_usuario)
        .join(Especialidad, AgendaDisponibilidad.id_especialidad == Especialidad.id_especialidad)
        .where(
            AgendaDisponibilidad.activa.is_(True),
            UsuarioInterno.activo.is_(True),
            UsuarioInterno.rol == "MEDICO",
            UsuarioInterno.numero_matricula.is_not(None),
            Especialidad.activa.is_(True),
        )
    )
    if specialty_id is not None:
        agendas_stmt = agendas_stmt.where(AgendaDisponibilidad.id_especialidad == specialty_id)

    rows = db.execute(agendas_stmt).all()
    by_prof: dict[UUID, tuple[UsuarioInterno, dict[UUID, Especialidad]]] = {}
    for _, prof, esp in rows:
        entry = by_prof.setdefault(prof.id_usuario, (prof, {}))
        entry[1][esp.id_especialidad] = esp

    result = [
        ProfesionalPublicResponse(
            id_usuario=prof.id_usuario,
            nombre_completo=prof.nombre_completo,
            numero_matricula=str(prof.numero_matricula),
            especialidades=[EspecialidadResponse.model_validate(e) for e in sorted(esps.values(), key=lambda x: x.nombre)],
        )
        for prof, esps in sorted(by_prof.values(), key=lambda item: item[0].nombre_completo)
    ]
    return result


def list_schedules(
    db: Session, *, professional_id: UUID | None = None, only_active: bool = False
) -> list[AgendaResponse]:
    stmt = (
        select(AgendaDisponibilidad, UsuarioInterno.nombre_completo, Especialidad.nombre)
        .join(UsuarioInterno, AgendaDisponibilidad.id_profesional == UsuarioInterno.id_usuario)
        .join(Especialidad, AgendaDisponibilidad.id_especialidad == Especialidad.id_especialidad)
        .order_by(AgendaDisponibilidad.dia_semana, AgendaDisponibilidad.hora_inicio)
    )
    if professional_id is not None:
        stmt = stmt.where(AgendaDisponibilidad.id_profesional == professional_id)
    if only_active:
        stmt = stmt.where(AgendaDisponibilidad.activa.is_(True))

    rows = db.execute(stmt).all()
    return [
        AgendaResponse(
            id_agenda=ag.id_agenda,
            id_profesional=ag.id_profesional,
            profesional_nombre=prof_name,
            id_especialidad=ag.id_especialidad,
            especialidad_nombre=esp_name,
            dia_semana=ag.dia_semana,
            hora_inicio=ag.hora_inicio,
            hora_fin=ag.hora_fin,
            duracion_minutos=ag.duracion_minutos,
            activa=ag.activa,
            updated_at=ag.updated_at,
        )
        for ag, prof_name, esp_name in rows
    ]


def create_schedule(db: Session, payload: AgendaCreate, actor: UsuarioInterno) -> AgendaResponse:
    prof = _validate_active_medico(db, payload.id_profesional)
    esp = db.get(Especialidad, payload.id_especialidad)
    if esp is None or not esp.activa:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Especialidad activa no encontrada.")

    # Prevent overlapping active windows for the same professional on the same weekday
    overlap = db.scalar(
        select(AgendaDisponibilidad).where(
            AgendaDisponibilidad.id_profesional == payload.id_profesional,
            AgendaDisponibilidad.dia_semana == payload.dia_semana,
            AgendaDisponibilidad.activa.is_(True),
            AgendaDisponibilidad.hora_inicio < payload.hora_fin,
            AgendaDisponibilidad.hora_fin > payload.hora_inicio,
        )
    )
    if overlap is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La franja horaria se superpone con otra agenda activa del mismo profesional.",
        )

    agenda = AgendaDisponibilidad(
        id_profesional=payload.id_profesional,
        id_especialidad=payload.id_especialidad,
        dia_semana=payload.dia_semana,
        hora_inicio=payload.hora_inicio,
        hora_fin=payload.hora_fin,
        duracion_minutos=payload.duracion_minutos,
        activa=True,
    )
    db.add(agenda)
    db.flush()
    record_audit_event(
        db,
        accion="ADMIN_CREAR_AGENDA_BASE",
        id_usuario=actor.id_usuario,
        metadata={"id_profesional": str(prof.id_usuario), "dia_semana": payload.dia_semana},
    )
    db.refresh(agenda)
    return AgendaResponse(
        id_agenda=agenda.id_agenda,
        id_profesional=agenda.id_profesional,
        profesional_nombre=prof.nombre_completo,
        id_especialidad=agenda.id_especialidad,
        especialidad_nombre=esp.nombre,
        dia_semana=agenda.dia_semana,
        hora_inicio=agenda.hora_inicio,
        hora_fin=agenda.hora_fin,
        duracion_minutos=agenda.duracion_minutos,
        activa=agenda.activa,
        updated_at=agenda.updated_at,
    )


def update_schedule(
    db: Session, agenda_id: UUID, payload: AgendaUpdate, actor: UsuarioInterno
) -> AgendaResponse:
    agenda = db.get(AgendaDisponibilidad, agenda_id)
    if agenda is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Franja horaria no encontrada.")

    updates = payload.model_dump(exclude_unset=True)
    new_start = updates.get("hora_inicio", agenda.hora_inicio)
    new_end = updates.get("hora_fin", agenda.hora_fin)
    if new_end <= new_start:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="hora_fin debe ser posterior a hora_inicio.")

    for k, v in updates.items():
        setattr(agenda, k, v)

    db.add(agenda)
    db.flush()
    record_audit_event(
        db,
        accion="ADMIN_ACTUALIZAR_AGENDA_BASE",
        id_usuario=actor.id_usuario,
        metadata={"id_agenda": str(agenda_id)},
    )
    db.refresh(agenda)
    prof = db.get(UsuarioInterno, agenda.id_profesional)
    esp = db.get(Especialidad, agenda.id_especialidad)
    return AgendaResponse(
        id_agenda=agenda.id_agenda,
        id_profesional=agenda.id_profesional,
        profesional_nombre=prof.nombre_completo if prof else None,
        id_especialidad=agenda.id_especialidad,
        especialidad_nombre=esp.nombre if esp else None,
        dia_semana=agenda.dia_semana,
        hora_inicio=agenda.hora_inicio,
        hora_fin=agenda.hora_fin,
        duracion_minutos=agenda.duracion_minutos,
        activa=agenda.activa,
        updated_at=agenda.updated_at,
    )


def delete_schedule(db: Session, agenda_id: UUID, actor: UsuarioInterno) -> None:
    agenda = db.get(AgendaDisponibilidad, agenda_id)
    if agenda is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Franja horaria no encontrada.")
    db.delete(agenda)
    record_audit_event(
        db,
        accion="ADMIN_ELIMINAR_AGENDA_BASE",
        id_usuario=actor.id_usuario,
        metadata={"id_agenda": str(agenda_id)},
    )


# --- 1B. Autogestión de Horario General y Excepciones por Fecha (MEDICO) ---


def create_my_schedule(db: Session, payload: MyScheduleCreate, actor: UsuarioInterno) -> AgendaResponse:
    """Allow an authenticated MEDICO to add a weekly schedule window to their own agenda."""
    full_payload = AgendaCreate(
        id_profesional=actor.id_usuario,
        id_especialidad=payload.id_especialidad,
        dia_semana=payload.dia_semana,
        hora_inicio=payload.hora_inicio,
        hora_fin=payload.hora_fin,
        duracion_minutos=payload.duracion_minutos,
    )
    return create_schedule(db, full_payload, actor)


def apply_my_general_schedule(
    db: Session, payload: MyGeneralScheduleApplyRequest, actor: UsuarioInterno
) -> list[AgendaResponse]:
    """Configure a doctor's general weekly schedule across selected weekdays in a single operation."""
    prof = _validate_active_medico(db, actor.id_usuario)
    esp = db.get(Especialidad, payload.id_especialidad)
    if esp is None or not esp.activa:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Especialidad activa no encontrada.")

    if payload.reemplazar_existentes:
        existing = list(
            db.scalars(
                select(AgendaDisponibilidad).where(AgendaDisponibilidad.id_profesional == actor.id_usuario)
            ).all()
        )
        for item in existing:
            db.delete(item)
        db.flush()

    for weekday in payload.dias_semana:
        if not payload.reemplazar_existentes:
            overlap = db.scalar(
                select(AgendaDisponibilidad).where(
                    AgendaDisponibilidad.id_profesional == actor.id_usuario,
                    AgendaDisponibilidad.dia_semana == weekday,
                    AgendaDisponibilidad.activa.is_(True),
                    AgendaDisponibilidad.hora_inicio < payload.hora_fin,
                    AgendaDisponibilidad.hora_fin > payload.hora_inicio,
                )
            )
            if overlap is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="La franja horaria se superpone con otra agenda activa en uno de los días seleccionados.",
                )
        db.add(
            AgendaDisponibilidad(
                id_profesional=prof.id_usuario,
                id_especialidad=esp.id_especialidad,
                dia_semana=weekday,
                hora_inicio=payload.hora_inicio,
                hora_fin=payload.hora_fin,
                duracion_minutos=payload.duracion_minutos,
                activa=True,
            )
        )

    db.flush()
    record_audit_event(
        db,
        accion="MEDICO_CONFIGURAR_HORARIO_GENERAL",
        id_usuario=actor.id_usuario,
        metadata={
            "dias_semana": payload.dias_semana,
            "hora_inicio": payload.hora_inicio.isoformat(),
            "hora_fin": payload.hora_fin.isoformat(),
            "duracion_minutos": payload.duracion_minutos,
            "reemplazar_existentes": payload.reemplazar_existentes,
        },
    )
    return list_schedules(db, professional_id=actor.id_usuario)


def update_my_schedule(
    db: Session, agenda_id: UUID, payload: AgendaUpdate, actor: UsuarioInterno
) -> AgendaResponse:
    agenda = db.get(AgendaDisponibilidad, agenda_id)
    if agenda is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Franja horaria no encontrada.")
    if agenda.id_profesional != actor.id_usuario:
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=actor.id_usuario,
            metadata={"rol": actor.rol, "reason": "Cross-doctor weekly schedule update blocked"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo podés modificar tus propias franjas horarias.",
        )
    return update_schedule(db, agenda_id, payload, actor)


def delete_my_schedule(db: Session, agenda_id: UUID, actor: UsuarioInterno) -> None:
    agenda = db.get(AgendaDisponibilidad, agenda_id)
    if agenda is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Franja horaria no encontrada.")
    if agenda.id_profesional != actor.id_usuario:
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=actor.id_usuario,
            metadata={"rol": actor.rol, "reason": "Cross-doctor weekly schedule delete blocked"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo podés eliminar tus propias franjas horarias.",
        )
    delete_schedule(db, agenda_id, actor)


def _to_excepcion_response(
    item: AgendaExcepcionDia, prof_name: str | None, esp_name: str | None
) -> AgendaExcepcionResponse:
    return AgendaExcepcionResponse(
        id_excepcion=item.id_excepcion,
        id_profesional=item.id_profesional,
        profesional_nombre=prof_name,
        id_especialidad=item.id_especialidad,
        especialidad_nombre=esp_name,
        fecha=item.fecha,
        no_atiende=item.no_atiende,
        hora_inicio=item.hora_inicio,
        hora_fin=item.hora_fin,
        duracion_minutos=item.duracion_minutos,
        motivo=item.motivo,
        updated_at=item.updated_at,
    )


def list_my_schedule_overrides(
    db: Session,
    actor: UsuarioInterno,
    *,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
) -> list[AgendaExcepcionResponse]:
    stmt = (
        select(AgendaExcepcionDia, Especialidad.nombre)
        .outerjoin(Especialidad, AgendaExcepcionDia.id_especialidad == Especialidad.id_especialidad)
        .where(AgendaExcepcionDia.id_profesional == actor.id_usuario)
        .order_by(AgendaExcepcionDia.fecha)
    )
    if fecha_desde is not None:
        stmt = stmt.where(AgendaExcepcionDia.fecha >= fecha_desde)
    if fecha_hasta is not None:
        stmt = stmt.where(AgendaExcepcionDia.fecha <= fecha_hasta)

    rows = db.execute(stmt).all()
    return [_to_excepcion_response(item, actor.nombre_completo, esp_name) for item, esp_name in rows]


def upsert_my_schedule_overrides(
    db: Session, payload: AgendaExcepcionBatchRequest, actor: UsuarioInterno
) -> list[AgendaExcepcionResponse]:
    """Create or update per-date schedule overrides for one date or extended across subsequent dates."""
    prof = _validate_active_medico(db, actor.id_usuario)
    esp_name: str | None = None
    esp_id: UUID | None = None
    if not payload.no_atiende:
        assert payload.id_especialidad is not None
        esp = db.get(Especialidad, payload.id_especialidad)
        if esp is None or not esp.activa:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Especialidad activa no encontrada.")
        esp_id = esp.id_especialidad
        esp_name = esp.nombre

    end_date = payload.fecha_fin or payload.fecha_inicio
    target_dates: list[date] = []
    cur = payload.fecha_inicio
    while cur <= end_date:
        if not payload.solo_dias_laborables or cur.weekday() < 5:
            target_dates.append(cur)
        cur += timedelta(days=1)

    if not target_dates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El rango seleccionado no contiene días aplicables con el filtro elegido.",
        )

    existing_rows = list(
        db.scalars(
            select(AgendaExcepcionDia).where(
                AgendaExcepcionDia.id_profesional == prof.id_usuario,
                AgendaExcepcionDia.fecha.in_(target_dates),
            )
        ).all()
    )
    by_date = {row.fecha: row for row in existing_rows}

    saved: list[AgendaExcepcionDia] = []
    clean_motivo = payload.motivo.strip() if payload.motivo and payload.motivo.strip() else None
    for d in target_dates:
        row = by_date.get(d)
        if row is None:
            row = AgendaExcepcionDia(
                id_profesional=prof.id_usuario,
                id_especialidad=None if payload.no_atiende else esp_id,
                fecha=d,
                no_atiende=payload.no_atiende,
                hora_inicio=None if payload.no_atiende else payload.hora_inicio,
                hora_fin=None if payload.no_atiende else payload.hora_fin,
                duracion_minutos=payload.duracion_minutos,
                motivo=clean_motivo,
            )
            db.add(row)
        else:
            row.no_atiende = payload.no_atiende
            row.id_especialidad = None if payload.no_atiende else esp_id
            row.hora_inicio = None if payload.no_atiende else payload.hora_inicio
            row.hora_fin = None if payload.no_atiende else payload.hora_fin
            row.duracion_minutos = payload.duracion_minutos
            row.motivo = clean_motivo
            db.add(row)
        saved.append(row)

    db.flush()
    record_audit_event(
        db,
        accion="MEDICO_CONFIGURAR_EXCEPCION_HORARIO",
        id_usuario=actor.id_usuario,
        metadata={
            "fecha_inicio": payload.fecha_inicio.isoformat(),
            "fecha_fin": end_date.isoformat(),
            "dias_aplicados": len(saved),
            "no_atiende": payload.no_atiende,
        },
    )
    for row in saved:
        db.refresh(row)

    return [_to_excepcion_response(row, prof.nombre_completo, esp_name) for row in saved]


def delete_my_schedule_override(db: Session, override_id: UUID, actor: UsuarioInterno) -> None:
    row = db.get(AgendaExcepcionDia, override_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Excepción de horario no encontrada.")
    if row.id_profesional != actor.id_usuario:
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=actor.id_usuario,
            metadata={"rol": actor.rol, "reason": "Cross-doctor schedule override delete blocked"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo podés eliminar tus propias excepciones de horario.",
        )
    fecha_str = row.fecha.isoformat()
    db.delete(row)
    record_audit_event(
        db,
        accion="MEDICO_ELIMINAR_EXCEPCION_HORARIO",
        id_usuario=actor.id_usuario,
        metadata={"id_excepcion": str(override_id), "fecha": fecha_str},
    )


# --- 2. Bloqueos de Agenda (RF-01 — Recepción / Médico) ---


def list_blocks(db: Session, *, professional_id: UUID | None = None) -> list[BloqueoAgenda]:
    stmt = select(BloqueoAgenda).order_by(BloqueoAgenda.fecha_hora_inicio)
    if professional_id is not None:
        stmt = stmt.where(BloqueoAgenda.id_profesional == professional_id)
    return list(db.scalars(stmt).all())


def create_block(db: Session, payload: BloqueoAgendaCreate, actor: UsuarioInterno) -> BloqueoAgenda:
    if actor.rol == "MEDICO" and payload.id_profesional != actor.id_usuario:
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=actor.id_usuario,
            metadata={"rol": actor.rol, "reason": "BUG-24 cross-doctor block creation blocked"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Un médico solo puede crear bloqueos sobre su propia agenda.",
        )
    _validate_active_medico(db, payload.id_profesional)
    block = BloqueoAgenda(
        id_profesional=payload.id_profesional,
        fecha_hora_inicio=_ensure_aware(payload.fecha_hora_inicio),
        fecha_hora_fin=_ensure_aware(payload.fecha_hora_fin),
        motivo=payload.motivo.strip(),
        creado_por=actor.id_usuario,
    )
    db.add(block)
    db.commit()
    db.refresh(block)
    return block


def delete_block(db: Session, block_id: UUID, actor: UsuarioInterno | None = None) -> None:
    block = db.get(BloqueoAgenda, block_id)
    if block is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bloqueo de agenda no encontrado.")
    if actor is not None and actor.rol == "MEDICO" and block.id_profesional != actor.id_usuario:
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=actor.id_usuario,
            metadata={"rol": actor.rol, "id_bloqueo": str(block_id), "reason": "BUG-24 cross-doctor block delete blocked"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Un médico solo puede eliminar bloqueos de su propia agenda.",
        )
    db.delete(block)
    db.commit()


# --- 3. Padrón y Alta Rápida de Pacientes (+ Agregar Paciente) ---


def list_patients(
    db: Session, *, dni: str | None = None, q: str | None = None, limit: int = 50
) -> list[Paciente]:
    safe_limit = max(1, min(limit, 200))
    stmt = select(Paciente).order_by(Paciente.nombre_completo).limit(safe_limit)
    if dni:
        clean = "".join(ch for ch in dni if ch.isdigit())
        stmt = stmt.where(Paciente.dni == clean)
    elif q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(or_(Paciente.nombre_completo.ilike(term), Paciente.dni.ilike(term)))
    return list(db.scalars(stmt).all())


def create_patient(db: Session, payload: PacienteCreate) -> Paciente:
    patient = Paciente(
        dni=payload.dni,
        nombre_completo=payload.nombre_completo,
        telefono_whatsapp=payload.telefono_whatsapp,
        email=payload.email.strip().lower() if payload.email else None,
        obra_social_prepaga=payload.obra_social_prepaga.strip() if payload.obra_social_prepaga else None,
        nro_afiliado=payload.nro_afiliado.strip() if payload.nro_afiliado else None,
    )
    db.add(patient)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Ya existe un paciente registrado con el DNI {payload.dni}.",
        ) from exc
    db.refresh(patient)
    return patient


def get_patient(db: Session, patient_id: UUID) -> Paciente:
    patient = db.get(Paciente, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paciente no encontrado.")
    return patient


def update_patient(db: Session, patient_id: UUID, payload: PacienteUpdate) -> Paciente:
    patient = get_patient(db, patient_id)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip()
            if k == "email":
                v = v.lower()
        setattr(patient, k, v)
    db.add(patient)
    db.commit()
    db.refresh(patient)
    return patient


# --- 4. Expiración TTL 5m (RN-02) y Grilla Horaria Anónima ---


def release_expired_holds(db: Session, *, now_utc: datetime | None = None, commit: bool = True) -> int:
    """Release SOLICITADO appointments whose 5-minute TTL lock expired (RN-02 / CA-01)."""
    ref_now = now_utc or datetime.now(timezone.utc)
    stmt = (
        update(Turno)
        .where(
            Turno.estado == "SOLICITADO",
            Turno.bloqueo_expira_en.is_not(None),
            Turno.bloqueo_expira_en <= ref_now,
        )
        .values(estado="CANCELADO", bloqueo_expira_en=None)
    )
    res = db.execute(stmt)
    if commit:
        db.commit()
    else:
        db.flush()
    return int(res.rowcount or 0)


def _load_active_overrides_map(
    db: Session,
    *,
    fecha_desde: date,
    fecha_hasta: date,
    professional_id: UUID | None = None,
) -> dict[tuple[UUID, date], tuple[AgendaExcepcionDia, str, str | None]]:
    """Load per-date overrides for active licensed physicians in [fecha_desde, fecha_hasta]."""
    stmt = (
        select(AgendaExcepcionDia, UsuarioInterno.nombre_completo, Especialidad.nombre)
        .join(UsuarioInterno, AgendaExcepcionDia.id_profesional == UsuarioInterno.id_usuario)
        .outerjoin(Especialidad, AgendaExcepcionDia.id_especialidad == Especialidad.id_especialidad)
        .where(
            AgendaExcepcionDia.fecha >= fecha_desde,
            AgendaExcepcionDia.fecha <= fecha_hasta,
            UsuarioInterno.activo.is_(True),
            UsuarioInterno.rol == "MEDICO",
            UsuarioInterno.numero_matricula.is_not(None),
        )
    )
    if professional_id is not None:
        stmt = stmt.where(AgendaExcepcionDia.id_profesional == professional_id)

    rows = db.execute(stmt).all()
    return {(ov.id_profesional, ov.fecha): (ov, prof_name, esp_name) for ov, prof_name, esp_name in rows}


def compute_available_slots(
    db: Session,
    *,
    professional_id: UUID | None = None,
    specialty_id: UUID | None = None,
    fecha_desde: date,
    fecha_hasta: date | None = None,
    max_slots: int = 50,
    now_utc: datetime | None = None,
) -> list[SlotDisponibleResponse]:
    """Compute anonymous free slots respecting weekly schedules, per-date overrides, blocks and active appointments."""
    ref_now = now_utc or datetime.now(timezone.utc)
    release_expired_holds(db, now_utc=ref_now, commit=True)

    end_date = fecha_hasta or fecha_desde
    if end_date < fecha_desde:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="fecha_hasta debe ser >= fecha_desde.")
    if (end_date - fecha_desde).days > 31:
        end_date = fecha_desde + timedelta(days=31)

    agendas_stmt = (
        select(AgendaDisponibilidad, UsuarioInterno.nombre_completo, Especialidad.nombre)
        .join(UsuarioInterno, AgendaDisponibilidad.id_profesional == UsuarioInterno.id_usuario)
        .join(Especialidad, AgendaDisponibilidad.id_especialidad == Especialidad.id_especialidad)
        .where(
            AgendaDisponibilidad.activa.is_(True),
            UsuarioInterno.activo.is_(True),
            UsuarioInterno.rol == "MEDICO",
            UsuarioInterno.numero_matricula.is_not(None),
            Especialidad.activa.is_(True),
        )
    )
    if professional_id is not None:
        agendas_stmt = agendas_stmt.where(AgendaDisponibilidad.id_profesional == professional_id)
    if specialty_id is not None:
        agendas_stmt = agendas_stmt.where(AgendaDisponibilidad.id_especialidad == specialty_id)

    agenda_rows = db.execute(agendas_stmt).all()
    overrides_map = _load_active_overrides_map(
        db,
        fecha_desde=fecha_desde,
        fecha_hasta=end_date,
        professional_id=professional_id,
    )

    prof_ids = {ag.id_profesional for ag, _, _ in agenda_rows} | {pid for pid, _ in overrides_map}
    if not prof_ids:
        return []

    range_start, _ = _day_bounds_ar(fecha_desde)
    _, range_end = _day_bounds_ar(end_date)

    blocks = list(
        db.scalars(
            select(BloqueoAgenda).where(
                BloqueoAgenda.id_profesional.in_(prof_ids),
                BloqueoAgenda.fecha_hora_inicio < range_end,
                BloqueoAgenda.fecha_hora_fin > range_start,
            )
        ).all()
    )

    occupied = list(
        db.scalars(
            select(Turno).where(
                Turno.id_profesional.in_(prof_ids),
                Turno.es_sobreturno.is_(False),
                Turno.estado.in_(ACTIVE_OCCUPYING_STATES),
                Turno.fecha_hora_inicio >= range_start,
                Turno.fecha_hora_inicio < range_end,
            )
        ).all()
    )

    occupied_set: set[tuple[UUID, datetime]] = {
        (t.id_profesional, _ensure_aware(t.fecha_hora_inicio).astimezone(timezone.utc))
        for t in occupied
    }

    agendas_by_prof_day: dict[tuple[UUID, int], list[tuple[AgendaDisponibilidad, str, str]]] = {}
    for ag, prof_name, esp_name in agenda_rows:
        agendas_by_prof_day.setdefault((ag.id_profesional, ag.dia_semana), []).append((ag, prof_name, esp_name))

    slots: list[SlotDisponibleResponse] = []
    cur_date = fecha_desde
    while cur_date <= end_date and len(slots) < max_slots:
        weekday = cur_date.weekday()
        for prof_id in prof_ids:
            # Build effective windows for (prof_id, cur_date): per-date override takes precedence over weekly schedule
            windows: list[tuple[time, time, int, UUID, str, str]] = []
            ov_entry = overrides_map.get((prof_id, cur_date))
            if ov_entry is not None:
                ov, prof_name, esp_name = ov_entry
                if (
                    not ov.no_atiende
                    and ov.hora_inicio is not None
                    and ov.hora_fin is not None
                    and ov.id_especialidad is not None
                    and (specialty_id is None or ov.id_especialidad == specialty_id)
                ):
                    windows.append(
                        (
                            ov.hora_inicio,
                            ov.hora_fin,
                            ov.duracion_minutos,
                            ov.id_especialidad,
                            prof_name,
                            esp_name or "Consulta",
                        )
                    )
            else:
                for ag, prof_name, esp_name in agendas_by_prof_day.get((prof_id, weekday), []):
                    windows.append(
                        (
                            ag.hora_inicio,
                            ag.hora_fin,
                            ag.duracion_minutos,
                            ag.id_especialidad,
                            prof_name,
                            esp_name,
                        )
                    )

            for h_ini, h_fin, dur, esp_id, prof_name, esp_name in windows:
                slot_dt = datetime.combine(cur_date, h_ini, tzinfo=ARGENTINA_TZ)
                window_end = datetime.combine(cur_date, h_fin, tzinfo=ARGENTINA_TZ)
                step = timedelta(minutes=dur)

                while slot_dt + step <= window_end:
                    slot_end = slot_dt + step
                    slot_utc = slot_dt.astimezone(timezone.utc)
                    if slot_utc > ref_now:
                        is_blocked = any(
                            b.id_profesional == prof_id
                            and _ensure_aware(b.fecha_hora_inicio) < slot_end
                            and _ensure_aware(b.fecha_hora_fin) > slot_dt
                            for b in blocks
                        )
                        if not is_blocked and (prof_id, slot_utc) not in occupied_set:
                            slots.append(
                                SlotDisponibleResponse(
                                    id_profesional=prof_id,
                                    profesional_nombre=prof_name,
                                    id_especialidad=esp_id,
                                    especialidad=esp_name,
                                    fecha_hora_inicio=slot_dt,
                                    duracion_minutos=dur,
                                )
                            )
                            if len(slots) >= max_slots:
                                break
                    slot_dt += step
                if len(slots) >= max_slots:
                    break
            if len(slots) >= max_slots:
                break
        cur_date += timedelta(days=1)

    slots.sort(key=lambda s: (s.fecha_hora_inicio, s.profesional_nombre))
    return slots[:max_slots]


def _compute_calendar_days(
    db: Session,
    *,
    year: int,
    month: int,
    professional_id: UUID | None = None,
    specialty_id: UUID | None = None,
    now_utc: datetime | None = None,
) -> list[CalendarDaySummary]:
    """Compute per-day operational and availability counts for a full calendar month (including per-date overrides)."""
    ref_now = now_utc or datetime.now(timezone.utc)
    release_expired_holds(db, now_utc=ref_now, commit=True)

    _, days_in_month = calendar.monthrange(year, month)
    first_day = date(year, month, 1)
    last_day = date(year, month, days_in_month)

    agendas_stmt = (
        select(AgendaDisponibilidad)
        .join(UsuarioInterno, AgendaDisponibilidad.id_profesional == UsuarioInterno.id_usuario)
        .join(Especialidad, AgendaDisponibilidad.id_especialidad == Especialidad.id_especialidad)
        .where(
            AgendaDisponibilidad.activa.is_(True),
            UsuarioInterno.activo.is_(True),
            UsuarioInterno.rol == "MEDICO",
            UsuarioInterno.numero_matricula.is_not(None),
            Especialidad.activa.is_(True),
        )
    )
    if professional_id is not None:
        agendas_stmt = agendas_stmt.where(AgendaDisponibilidad.id_profesional == professional_id)
    if specialty_id is not None:
        agendas_stmt = agendas_stmt.where(AgendaDisponibilidad.id_especialidad == specialty_id)

    agendas = list(db.scalars(agendas_stmt).all())
    overrides_map = _load_active_overrides_map(
        db,
        fecha_desde=first_day,
        fecha_hasta=last_day,
        professional_id=professional_id,
    )
    prof_ids = {ag.id_profesional for ag in agendas} | {pid for pid, _ in overrides_map}

    range_start, _ = _day_bounds_ar(first_day)
    _, range_end = _day_bounds_ar(last_day)

    blocks: list[BloqueoAgenda] = []
    if prof_ids:
        blocks = list(
            db.scalars(
                select(BloqueoAgenda).where(
                    BloqueoAgenda.id_profesional.in_(prof_ids),
                    BloqueoAgenda.fecha_hora_inicio < range_end,
                    BloqueoAgenda.fecha_hora_fin > range_start,
                )
            ).all()
        )

    appts_stmt = select(Turno).where(
        Turno.fecha_hora_inicio >= range_start,
        Turno.fecha_hora_inicio < range_end,
    )
    if professional_id is not None:
        appts_stmt = appts_stmt.where(Turno.id_profesional == professional_id)
    if specialty_id is not None:
        appts_stmt = appts_stmt.where(Turno.id_especialidad == specialty_id)
    month_appts = list(db.scalars(appts_stmt).all())

    occupied_slots_set: set[tuple[UUID, datetime]] = set()
    occupied_by_day: dict[date, int] = {}
    total_by_day: dict[date, int] = {}
    for t in month_appts:
        dt_ar = _ensure_aware(t.fecha_hora_inicio).astimezone(ARGENTINA_TZ)
        day_key = dt_ar.date()
        total_by_day[day_key] = total_by_day.get(day_key, 0) + 1
        if t.estado != "CANCELADO":
            occupied_by_day[day_key] = occupied_by_day.get(day_key, 0) + 1
        if not t.es_sobreturno and t.estado in ACTIVE_OCCUPYING_STATES:
            occupied_slots_set.add((t.id_profesional, _ensure_aware(t.fecha_hora_inicio).astimezone(timezone.utc)))

    agendas_by_prof_day: dict[tuple[UUID, int], list[AgendaDisponibilidad]] = {}
    for ag in agendas:
        agendas_by_prof_day.setdefault((ag.id_profesional, ag.dia_semana), []).append(ag)

    summaries: list[CalendarDaySummary] = []
    for day_num in range(1, days_in_month + 1):
        cur_date = date(year, month, day_num)
        weekday = cur_date.weekday()
        tiene_agenda = False
        free_count = 0
        blocked_any = False
        has_special_override = False

        for prof_id in prof_ids:
            day_windows: list[tuple[time, time, int]] = []
            ov_entry = overrides_map.get((prof_id, cur_date))
            if ov_entry is not None:
                ov = ov_entry[0]
                has_special_override = True
                if ov.no_atiende:
                    blocked_any = True
                elif (
                    ov.hora_inicio is not None
                    and ov.hora_fin is not None
                    and (specialty_id is None or ov.id_especialidad == specialty_id)
                ):
                    day_windows.append((ov.hora_inicio, ov.hora_fin, ov.duracion_minutos))
            else:
                for ag in agendas_by_prof_day.get((prof_id, weekday), []):
                    day_windows.append((ag.hora_inicio, ag.hora_fin, ag.duracion_minutos))

            if day_windows:
                tiene_agenda = True

            for h_ini, h_fin, dur in day_windows:
                slot_dt = datetime.combine(cur_date, h_ini, tzinfo=ARGENTINA_TZ)
                window_end = datetime.combine(cur_date, h_fin, tzinfo=ARGENTINA_TZ)
                step = timedelta(minutes=dur)
                if any(
                    b.id_profesional == prof_id
                    and _ensure_aware(b.fecha_hora_inicio) < window_end
                    and _ensure_aware(b.fecha_hora_fin) > slot_dt
                    for b in blocks
                ):
                    blocked_any = True

                while slot_dt + step <= window_end:
                    slot_end = slot_dt + step
                    slot_utc = slot_dt.astimezone(timezone.utc)
                    if slot_utc > ref_now:
                        is_blocked = any(
                            b.id_profesional == prof_id
                            and _ensure_aware(b.fecha_hora_inicio) < slot_end
                            and _ensure_aware(b.fecha_hora_fin) > slot_dt
                            for b in blocks
                        )
                        if not is_blocked and (prof_id, slot_utc) not in occupied_slots_set:
                            free_count += 1
                    slot_dt += step

        summaries.append(
            CalendarDaySummary(
                fecha=cur_date,
                turnos_ocupados=occupied_by_day.get(cur_date, 0),
                turnos_totales=total_by_day.get(cur_date, 0),
                slots_libres=free_count,
                tiene_agenda=tiene_agenda,
                bloqueado=blocked_any,
                horario_especial=has_special_override,
            )
        )

    return summaries


def compute_operational_calendar_summary(
    db: Session,
    *,
    year: int,
    month: int,
    actor: UsuarioInterno,
    professional_id: UUID | None = None,
    specialty_id: UUID | None = None,
) -> CalendarMonthSummaryResponse:
    """Monthly operational calendar summary for RECEPCIONISTA/MEDICO (enforces cross-doctor isolation)."""
    effective_prof_id = actor.id_usuario if actor.rol == "MEDICO" else professional_id
    days = _compute_calendar_days(
        db,
        year=year,
        month=month,
        professional_id=effective_prof_id,
        specialty_id=specialty_id,
    )
    return CalendarMonthSummaryResponse(year=year, month=month, days=days)


def compute_public_calendar_summary(
    db: Session,
    *,
    year: int,
    month: int,
    professional_id: UUID | None = None,
    specialty_id: UUID | None = None,
) -> PublicCalendarMonthSummaryResponse:
    """Anonymous monthly availability summary for /reservar (Ley 25.326: zero patient or occupied counts)."""
    days = _compute_calendar_days(
        db,
        year=year,
        month=month,
        professional_id=professional_id,
        specialty_id=specialty_id,
    )
    return PublicCalendarMonthSummaryResponse(
        year=year,
        month=month,
        days=[
            PublicCalendarDaySummary(
                fecha=d.fecha,
                slots_libres=d.slots_libres,
                tiene_agenda=d.tiene_agenda,
            )
            for d in days
        ],
    )


def _find_matching_schedule_and_check_blocks(
    db: Session, *, professional_id: UUID, slot_dt: datetime, specialty_id: UUID | None
) -> AgendaDisponibilidad | AgendaExcepcionDia:
    slot_ar = _ensure_aware(slot_dt).astimezone(ARGENTINA_TZ)
    target_date = slot_ar.date()

    # Check per-date schedule override FIRST (replaces weekly schedule for that date)
    override = db.scalar(
        select(AgendaExcepcionDia).where(
            AgendaExcepcionDia.id_profesional == professional_id,
            AgendaExcepcionDia.fecha == target_date,
        )
    )

    matched: AgendaDisponibilidad | AgendaExcepcionDia | None = None
    if override is not None:
        if override.no_atiende:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El profesional configuró esta fecha como día sin atención.",
            )
        if (
            override.hora_inicio is not None
            and override.hora_fin is not None
            and (specialty_id is None or override.id_especialidad == specialty_id)
        ):
            win_start = datetime.combine(target_date, override.hora_inicio, tzinfo=ARGENTINA_TZ)
            win_end = datetime.combine(target_date, override.hora_fin, tzinfo=ARGENTINA_TZ)
            if win_start <= slot_ar and slot_ar + timedelta(minutes=override.duracion_minutos) <= win_end:
                delta_minutes = int((slot_ar - win_start).total_seconds() // 60)
                if delta_minutes % override.duracion_minutos == 0 and (slot_ar - win_start).total_seconds() % 60 == 0:
                    matched = override
    else:
        weekday = slot_ar.weekday()
        stmt = select(AgendaDisponibilidad).where(
            AgendaDisponibilidad.id_profesional == professional_id,
            AgendaDisponibilidad.dia_semana == weekday,
            AgendaDisponibilidad.activa.is_(True),
        )
        if specialty_id is not None:
            stmt = stmt.where(AgendaDisponibilidad.id_especialidad == specialty_id)

        agendas = list(db.scalars(stmt).all())
        for ag in agendas:
            win_start = datetime.combine(target_date, ag.hora_inicio, tzinfo=ARGENTINA_TZ)
            win_end = datetime.combine(target_date, ag.hora_fin, tzinfo=ARGENTINA_TZ)
            if win_start <= slot_ar and slot_ar + timedelta(minutes=ag.duracion_minutos) <= win_end:
                delta_minutes = int((slot_ar - win_start).total_seconds() // 60)
                if delta_minutes % ag.duracion_minutos == 0 and (slot_ar - win_start).total_seconds() % 60 == 0:
                    matched = ag
                    break

    if matched is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El horario solicitado no corresponde a una franja disponible de la agenda del profesional.",
        )

    slot_end = slot_ar + timedelta(minutes=matched.duracion_minutos)
    block = db.scalar(
        select(BloqueoAgenda).where(
            BloqueoAgenda.id_profesional == professional_id,
            BloqueoAgenda.fecha_hora_inicio < slot_end,
            BloqueoAgenda.fecha_hora_fin > slot_ar,
        )
    )
    if block is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"El horario se encuentra bloqueado en la agenda ({block.motivo}).",
        )

    return matched


# --- 5. Reserva Multicanal (Portal Público TTL 5m + Interna con Sobreturnos) ---


def create_public_hold(db: Session, payload: PublicHoldRequest) -> TurnoResponse:
    """Atomic 5-minute TTL reservation lock for Web/WhatsApp channels (RN-01, RN-02, CA-01)."""
    now_utc = datetime.now(timezone.utc)
    release_expired_holds(db, now_utc=now_utc, commit=True)

    _validate_active_medico(db, payload.id_profesional)
    slot_dt = _ensure_aware(payload.fecha_hora_inicio)
    if slot_dt.astimezone(timezone.utc) <= now_utc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se pueden reservar turnos en horarios pasados.",
        )

    agenda = _find_matching_schedule_and_check_blocks(
        db,
        professional_id=payload.id_profesional,
        slot_dt=slot_dt,
        specialty_id=payload.id_especialidad,
    )

    # Identify or upsert patient by DNI (safe minimal upsert)
    patient = db.scalar(select(Paciente).where(Paciente.dni == payload.dni))
    if patient is None:
        patient = Paciente(
            dni=payload.dni,
            nombre_completo=payload.nombre_completo.strip(),
            telefono_whatsapp=payload.telefono_whatsapp.strip(),
            email=payload.email.strip().lower() if payload.email else None,
            obra_social_prepaga=payload.obra_social_prepaga.strip() if payload.obra_social_prepaga else None,
            nro_afiliado=payload.nro_afiliado.strip() if payload.nro_afiliado else None,
        )
        db.add(patient)
        db.flush()
    else:
        active_holds = (
            db.scalar(
                select(func.count())
                .select_from(Turno)
                .where(
                    Turno.id_paciente == patient.id_paciente,
                    Turno.estado == "SOLICITADO",
                )
            )
            or 0
        )
        if active_holds >= MAX_ACTIVE_PUBLIC_HOLDS_PER_DNI:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Ya tenés {MAX_ACTIVE_PUBLIC_HOLDS_PER_DNI} reservas temporales pendientes (TTL 5m). "
                    "Confirmá o cancelá alguna antes de bloquear otro horario."
                ),
            )

    turno = Turno(
        id_paciente=patient.id_paciente,
        id_profesional=payload.id_profesional,
        id_especialidad=agenda.id_especialidad,
        fecha_hora_inicio=slot_dt.astimezone(timezone.utc),
        duracion_minutos=agenda.duracion_minutos,
        es_sobreturno=False,  # RN-01: automated channels NEVER grant sobreturnos
        canal_origen=payload.canal_origen,
        estado="SOLICITADO",
        bloqueo_expira_en=now_utc + timedelta(minutes=HOLD_TTL_MINUTES),
    )
    db.add(turno)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        next_slots = compute_available_slots(
            db,
            professional_id=payload.id_profesional,
            fecha_desde=slot_dt.astimezone(ARGENTINA_TZ).date(),
            fecha_hasta=slot_dt.astimezone(ARGENTINA_TZ).date() + timedelta(days=7),
            max_slots=5,
            now_utc=now_utc,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "El horario seleccionado acaba de ser bloqueado o reservado por otro paciente (CA-01 / RN-02).",
                "next_available_slots": [s.model_dump(mode="json") for s in next_slots],
            },
        ) from exc

    db.refresh(turno)
    return _load_turno_response(db, turno)


def confirm_public_hold(
    db: Session, turno_id: UUID, payload: PublicConfirmHoldRequest
) -> TurnoResponse:
    now_utc = datetime.now(timezone.utc)
    turno = db.get(Turno, turno_id)
    if turno is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Turno no encontrado.")

    patient = db.get(Paciente, turno.id_paciente)
    if patient is None or patient.dni != payload.dni:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="El DNI no corresponde al titular del turno.")

    if turno.estado != "SOLICITADO":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"El turno no se encuentra en espera de confirmación (estado actual: {turno.estado}).",
        )

    if turno.bloqueo_expira_en is not None and _ensure_aware(turno.bloqueo_expira_en) <= now_utc:
        turno.estado = "CANCELADO"
        turno.bloqueo_expira_en = None
        db.add(turno)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="El bloqueo temporal de 5 minutos expiró (RN-02). El horario fue liberado.",
        )

    turno.estado = "RESERVADO"
    turno.bloqueo_expira_en = None
    if payload.observaciones:
        turno.observaciones = payload.observaciones.strip()
    db.add(turno)
    db.commit()
    db.refresh(turno)
    return _load_turno_response(db, turno)


def confirm_public_attendance(
    db: Session, turno_id: UUID, payload: PublicConfirmHoldRequest
) -> TurnoResponse:
    turno = db.get(Turno, turno_id)
    if turno is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Turno no encontrado.")

    patient = db.get(Paciente, turno.id_paciente)
    if patient is None or patient.dni != payload.dni:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="El DNI no corresponde al titular del turno.")

    if turno.estado != "RESERVADO":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Solo se puede confirmar asistencia de un turno RESERVADO (actual: {turno.estado}).",
        )

    turno.estado = "CONFIRMADO"
    db.add(turno)
    db.commit()
    db.refresh(turno)
    return _load_turno_response(db, turno)


def cancel_public_appointment(
    db: Session,
    turno_id: UUID,
    payload: PublicCancelRequest,
    *,
    create_handoff: bool = True,
) -> PublicCancelResponse:
    """Cancel from public Web/Bot enforcing configurable RN-06 cancellation window."""
    now_utc = datetime.now(timezone.utc)
    turno = db.get(Turno, turno_id)
    if turno is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Turno no encontrado.")

    patient = db.get(Paciente, turno.id_paciente)
    if patient is None or patient.dni != payload.dni:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="El DNI no corresponde al titular del turno.")

    if turno.estado == "SOLICITADO":
        turno.estado = "CANCELADO"
        turno.bloqueo_expira_en = None
        db.add(turno)
        db.commit()
        return PublicCancelResponse(
            cancelled_automatically=True,
            estado="CANCELADO",
            detail="Bloqueo temporal liberado correctamente.",
        )

    if turno.estado not in ("RESERVADO", "CONFIRMADO"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"El turno en estado {turno.estado} no puede cancelarse por canal automático.",
        )

    params = get_or_create_parameters(db)
    hours_remaining = (_ensure_aware(turno.fecha_hora_inicio).astimezone(timezone.utc) - now_utc).total_seconds() / 3600

    if hours_remaining >= params.horas_limite_cancelacion_bot:
        turno.estado = "CANCELADO"
        turno.bloqueo_expira_en = None
        db.add(turno)
        db.commit()
        return PublicCancelResponse(
            cancelled_automatically=True,
            estado="CANCELADO",
            detail="Turno cancelado automáticamente y horario liberado (RN-06).",
        )

    # Less than RN-06 window -> reject automatic cancellation and create Reception Handoff ticket (CA-02)
    detail_msg = (
        f"RN-06: No es posible cancelar automáticamente faltando menos de "
        f"{params.horas_limite_cancelacion_bot} hs. Tu solicitud fue derivada a Recepción."
    )
    if not create_handoff:
        return PublicCancelResponse(
            cancelled_automatically=False,
            estado=turno.estado,
            handoff_created=False,
            handoff_session_id=None,
            detail=detail_msg,
        )

    handoff = SesionWhatsAppHandoff(
        id_paciente=patient.id_paciente,
        telefono_whatsapp=patient.telefono_whatsapp,
        modo_actual="HANDOFF_RECEPCION",
        resumen_contexto={
            "dni": patient.dni,
            "nombre": patient.nombre_completo,
            "id_turno": str(turno.id_turno),
            "fecha_hora_inicio": turno.fecha_hora_inicio.isoformat(),
            "motivo": payload.motivo or f"Intento de cancelación con menos de {params.horas_limite_cancelacion_bot}h (RN-06)",
            "horas_restantes": round(hours_remaining, 2),
        },
        estado_ticket="ABIERTO",
        es_alerta_cancelacion_tardia=True,
    )
    db.add(handoff)
    db.commit()
    db.refresh(handoff)
    return PublicCancelResponse(
        cancelled_automatically=False,
        estado=turno.estado,
        handoff_created=True,
        handoff_session_id=handoff.id_sesion,
        detail=detail_msg,
    )


def create_internal_appointment(
    db: Session, payload: InternalAppointmentCreate, actor: UsuarioInterno
) -> TurnoResponse:
    """Create appointment or exclusive sobreturno (RN-01) from authenticated Reception or Doctor."""
    now_utc = datetime.now(timezone.utc)
    release_expired_holds(db, now_utc=now_utc, commit=True)

    patient = get_patient(db, payload.id_paciente)
    _validate_active_medico(db, payload.id_profesional)

    slot_dt = _ensure_aware(payload.fecha_hora_inicio).astimezone(timezone.utc)
    if slot_dt < now_utc - timedelta(minutes=5):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se pueden agendar turnos en fechas u horarios pasados.",
        )

    resolved_specialty_id = payload.id_especialidad
    if not payload.es_sobreturno:
        matched_agenda = _find_matching_schedule_and_check_blocks(
            db,
            professional_id=payload.id_profesional,
            slot_dt=slot_dt,
            specialty_id=payload.id_especialidad,
        )
        if resolved_specialty_id is None:
            resolved_specialty_id = matched_agenda.id_especialidad

    turno = Turno(
        id_paciente=patient.id_paciente,
        id_profesional=payload.id_profesional,
        id_especialidad=resolved_specialty_id,
        fecha_hora_inicio=slot_dt,
        duracion_minutos=payload.duracion_minutos,
        es_sobreturno=payload.es_sobreturno,  # RN-01: allowed for RECEPCIONISTA & MEDICO
        canal_origen="RECEPCION",
        estado=payload.estado_inicial,
        observaciones=payload.observaciones.strip() if payload.observaciones else None,
    )
    db.add(turno)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un turno activo en ese horario. Si deseás superponerlo, marcá es_sobreturno=true (RN-01).",
        ) from exc

    db.refresh(turno)
    return _load_turno_response(db, turno)


def list_appointments(
    db: Session,
    *,
    fecha: date | None = None,
    professional_id: UUID | None = None,
    estado: str | None = None,
    patient_id: UUID | None = None,
) -> list[TurnoResponse]:
    release_expired_holds(db, commit=True)

    stmt = (
        select(Turno, Paciente, UsuarioInterno, Especialidad)
        .join(Paciente, Turno.id_paciente == Paciente.id_paciente)
        .join(UsuarioInterno, Turno.id_profesional == UsuarioInterno.id_usuario)
        .outerjoin(Especialidad, Turno.id_especialidad == Especialidad.id_especialidad)
        .order_by(Turno.fecha_hora_inicio, Turno.es_sobreturno)
    )
    if fecha is not None:
        start, end = _day_bounds_ar(fecha)
        stmt = stmt.where(and_(Turno.fecha_hora_inicio >= start, Turno.fecha_hora_inicio < end))
    if professional_id is not None:
        stmt = stmt.where(Turno.id_profesional == professional_id)
    if estado is not None:
        stmt = stmt.where(Turno.estado == estado)
    if patient_id is not None:
        stmt = stmt.where(Turno.id_paciente == patient_id)

    rows = db.execute(stmt).all()
    return [_serialize_turno(t, p, prof, esp) for t, p, prof, esp in rows]


def transition_appointment(
    db: Session,
    *,
    turno_id: UUID,
    nuevo_estado: str,
    actor: UsuarioInterno,
    observaciones: str | None = None,
) -> TurnoResponse:
    """Enforce full 9-state machine transitions and role permissions (Design.md §6.1 & RF-05)."""
    turno = db.get(Turno, turno_id)
    if turno is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Turno no encontrado.")

    allowed_targets = VALID_TRANSITIONS.get(turno.estado, set())
    if nuevo_estado not in allowed_targets:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Transición inválida: no se puede pasar de {turno.estado} a {nuevo_estado}.",
        )

    if nuevo_estado == "FINALIZADO" and actor.rol != "MEDICO":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el rol MEDICO puede finalizar una atención (RN-03).",
        )

    if (
        actor.rol == "MEDICO"
        and turno.id_profesional != actor.id_usuario
        and nuevo_estado in ("EN_ATENCION", "FINALIZADO", "CANCELADO", "AUSENTE")
    ):
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=actor.id_usuario,
            metadata={
                "rol": actor.rol,
                "id_turno": str(turno.id_turno),
                "nuevo_estado": nuevo_estado,
                "reason": "BUG-24 cross-doctor appointment transition blocked",
            },
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Un médico solo puede operar sobre turnos asignados a su propia agenda.",
        )

    now_utc = datetime.now(timezone.utc)
    turno.estado = nuevo_estado
    if nuevo_estado == "EN_SALA_DE_ESPERA":
        turno.hora_llegada_sala = now_utc
    if nuevo_estado in ("RESERVADO", "CANCELADO"):
        turno.bloqueo_expira_en = None
    if observaciones:
        turno.observaciones = observaciones.strip()

    db.add(turno)
    db.commit()
    db.refresh(turno)
    return _load_turno_response(db, turno)


# --- 6. Sala de Espera en Vivo (RF-05) ---


def get_waiting_room(
    db: Session, *, fecha: date | None = None, professional_id: UUID | None = None
) -> WaitingRoomResponse:
    now_utc = datetime.now(timezone.utc)
    target_date = fecha or now_utc.astimezone(ARGENTINA_TZ).date()
    start, end = _day_bounds_ar(target_date)

    stmt = (
        select(Turno, Paciente, UsuarioInterno, Especialidad)
        .join(Paciente, Turno.id_paciente == Paciente.id_paciente)
        .join(UsuarioInterno, Turno.id_profesional == UsuarioInterno.id_usuario)
        .outerjoin(Especialidad, Turno.id_especialidad == Especialidad.id_especialidad)
        .where(
            Turno.fecha_hora_inicio >= start,
            Turno.fecha_hora_inicio < end,
            Turno.estado.in_(("EN_SALA_DE_ESPERA", "EN_ATENCION")),
        )
        .order_by(Turno.hora_llegada_sala.asc().nullslast(), Turno.fecha_hora_inicio.asc())
    )
    if professional_id is not None:
        stmt = stmt.where(Turno.id_profesional == professional_id)

    rows = db.execute(stmt).all()
    waiting: list[WaitingRoomEntryResponse] = []
    in_care: list[WaitingRoomEntryResponse] = []

    for turno, pac, prof, esp in rows:
        llegada = _ensure_aware(turno.hora_llegada_sala) if turno.hora_llegada_sala else None
        minutos_espera = max(0, int((now_utc - llegada.astimezone(timezone.utc)).total_seconds() // 60)) if llegada else 0
        entry = WaitingRoomEntryResponse(
            id_turno=turno.id_turno,
            id_paciente=pac.id_paciente,
            paciente_dni=pac.dni,
            paciente_nombre=pac.nombre_completo,
            obra_social_prepaga=pac.obra_social_prepaga,
            id_profesional=prof.id_usuario,
            profesional_nombre=prof.nombre_completo,
            especialidad_nombre=esp.nombre if esp else None,
            fecha_hora_inicio=turno.fecha_hora_inicio,
            es_sobreturno=turno.es_sobreturno,
            estado=turno.estado,  # type: ignore[arg-type]
            hora_llegada_sala=turno.hora_llegada_sala,
            minutos_espera=minutos_espera,
        )
        if turno.estado == "EN_SALA_DE_ESPERA":
            waiting.append(entry)
        else:
            in_care.append(entry)

    return WaitingRoomResponse(fecha=target_date, en_sala_de_espera=waiting, en_atencion=in_care)


# --- 7. Cancelar Jornada por Imprevisto (H-03) ---


def cancel_professional_day(
    db: Session, payload: CancelDayRequest, actor: UsuarioInterno
) -> CancelDayResponse:
    """H-03: Block full day, move active appointments to REPROGRAMACION_PENDIENTE, and queue priority WA handoffs."""
    if actor.rol == "MEDICO" and payload.id_profesional != actor.id_usuario:
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=actor.id_usuario,
            metadata={"rol": actor.rol, "reason": "BUG-24 cross-doctor cancel-day blocked"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Un médico solo puede cancelar su propia jornada (H-03).",
        )
    prof = _validate_active_medico(db, payload.id_profesional)
    day_start, day_end = _day_bounds_ar(payload.fecha)

    # 1. Create full-day block so no new slots can be booked
    block = BloqueoAgenda(
        id_profesional=prof.id_usuario,
        fecha_hora_inicio=day_start,
        fecha_hora_fin=day_end - timedelta(seconds=1),
        motivo=f"Jornada cancelada por imprevisto (H-03): {payload.motivo.strip()}",
        creado_por=actor.id_usuario,
    )
    db.add(block)
    db.flush()

    # 2. Fetch all affected appointments for the day
    rows = db.execute(
        select(Turno, Paciente)
        .join(Paciente, Turno.id_paciente == Paciente.id_paciente)
        .where(
            Turno.id_profesional == prof.id_usuario,
            Turno.fecha_hora_inicio >= day_start,
            Turno.fecha_hora_inicio < day_end,
            Turno.estado.in_(AFFECTED_BY_DAY_CANCEL_STATES),
        )
        .order_by(Turno.fecha_hora_inicio)
    ).all()

    notifications: list[CancelDayNotificationItem] = []
    for turno, patient in rows:
        turno.estado = "REPROGRAMACION_PENDIENTE"
        turno.bloqueo_expira_en = None
        turno.observaciones = f"H-03 Cancelación de jornada: {payload.motivo.strip()}"
        db.add(turno)

        hora_local = _ensure_aware(turno.fecha_hora_inicio).astimezone(ARGENTINA_TZ).strftime("%H:%M")
        mensaje = (
            f"Hola {patient.nombre_completo}, te informamos que la jornada de {prof.nombre_completo} "
            f"del {payload.fecha.isoformat()} ({hora_local} hs) debió suspenderse por un imprevisto. "
            f"Tu turno tiene prioridad de reprogramación en Recepción."
        )
        handoff = SesionWhatsAppHandoff(
            id_paciente=patient.id_paciente,
            telefono_whatsapp=patient.telefono_whatsapp,
            modo_actual="HANDOFF_RECEPCION",
            resumen_contexto={
                "prioridad": "ALTA_H03",
                "dni": patient.dni,
                "nombre": patient.nombre_completo,
                "id_turno": str(turno.id_turno),
                "profesional": prof.nombre_completo,
                "motivo_cancelacion": payload.motivo.strip(),
                "aviso_wa_enviado": mensaje,
            },
            estado_ticket="ABIERTO",
            es_alerta_cancelacion_tardia=False,
        )
        db.add(handoff)
        db.flush()
        notifications.append(
            CancelDayNotificationItem(
                id_turno=turno.id_turno,
                id_paciente=patient.id_paciente,
                paciente_nombre=patient.nombre_completo,
                telefono_whatsapp=patient.telefono_whatsapp,
                handoff_session_id=handoff.id_sesion,
                mensaje_whatsapp_enviado=mensaje,
            )
        )

    record_audit_event(
        db,
        accion="CANCELAR_JORNADA_H03",
        id_usuario=actor.id_usuario,
        metadata={
            "id_profesional": str(prof.id_usuario),
            "fecha": payload.fecha.isoformat(),
            "turnos_afectados": len(notifications),
        },
        commit=False,
    )
    db.commit()

    return CancelDayResponse(
        id_profesional=prof.id_usuario,
        profesional_nombre=prof.nombre_completo,
        fecha=payload.fecha,
        id_bloqueo_creado=block.id_bloqueo,
        turnos_afectados=len(notifications),
        notificaciones_prioritarias=notifications,
    )
