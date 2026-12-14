"""Hybrid WhatsApp Orchestrator (Diagrama 2 — Design.md §6.2), Handoff Inbox, Meta Webhook & Reminders (RF-03, RF-04, RN-04, RN-06)."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import logging
import re
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.domains.scheduling_whatsapp.llm_connector import (
    analyze_message_with_llm,
    detect_clinical_content,
    detect_prompt_injection,
    sanitize_user_message,
)
from app.domains.scheduling_whatsapp.models import (
    Especialidad,
    Paciente,
    SesionWhatsAppHandoff,
    Turno,
)
from app.domains.scheduling_whatsapp.schemas import (
    HandoffTicketResponse,
    PublicCancelRequest,
    PublicConfirmHoldRequest,
    PublicHoldRequest,
    ReminderDispatchItem,
    ReminderDispatchResponse,
    WhatsAppOrchestratorResponse,
)
from app.domains.scheduling_whatsapp.service import (
    cancel_public_appointment,
    compute_available_slots,
    confirm_public_attendance,
    confirm_public_hold,
    create_public_hold,
)
from app.domains.security_admin.crypto import ARGENTINA_TZ
from app.domains.security_admin.models import UsuarioInterno
from app.domains.security_admin.service import get_or_create_parameters, record_audit_event

logger = logging.getLogger("turnosmed.whatsapp")

MAX_CONSECUTIVE_ERRORS = 2
_DNI_REGEX = re.compile(r"\b(\d{6,10})\b")
_HANDOFF_KEYWORDS = ("recepcion", "recepción", "humano", "operador", "secretaria", "ayuda", "hablar con alguien")
_MENU_OPTIONS = [
    "1 - Reservar turno",
    "2 - Consultar mis turnos",
    "3 - Cancelar un turno",
    "4 - Confirmar asistencia",
    "0 - Hablar con Recepción",
]


def verify_meta_webhook_signature(raw_body: bytes, signature_header: str | None) -> bool:
    """Validate Meta WhatsApp Cloud API X-Hub-Signature-256 HMAC-SHA256 signature."""
    app_secret = get_settings().whatsapp_app_secret
    if not app_secret or app_secret.startswith("CHANGE_ME"):
        return False
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


def send_meta_whatsapp_text(to_phone: str, text_body: str) -> bool:
    """Send outbound WhatsApp text via Meta Cloud API if credentials are configured; otherwise no-op cleanly."""
    cfg = get_settings()
    if (
        not cfg.whatsapp_access_token
        or cfg.whatsapp_access_token.startswith("CHANGE_ME")
        or not cfg.whatsapp_phone_number_id
        or cfg.whatsapp_phone_number_id.startswith("CHANGE_ME")
    ):
        return False

    url = f"https://graph.facebook.com/{cfg.whatsapp_api_version}/{cfg.whatsapp_phone_number_id}/messages"
    try:
        resp = httpx.post(
            url,
            headers={
                "Authorization": f"Bearer {cfg.whatsapp_access_token}",
                "Content-Type": "application/json",
            },
            json={
                "messaging_product": "whatsapp",
                "to": re.sub(r"\D", "", to_phone),
                "type": "text",
                "text": {"body": text_body[:4096]},
            },
            timeout=10.0,
        )
        return resp.status_code in (200, 201)
    except Exception:
        logger.warning("Outbound Meta WhatsApp API call failed", exc_info=True)
        return False


def normalize_whatsapp_phone(phone: str) -> str:
    """Normalize phone numbers to canonical +<digits> format (handles Meta raw digits & URL '+' decoding)."""
    digits = re.sub(r"\D", "", phone or "")
    return f"+{digits}" if digits else "unknown"


def _append_chat(ctx: dict[str, Any], *, sender: str, text: str) -> None:
    msgs = list(ctx.get("mensajes", []))
    msgs.append(
        {
            "sender": sender,
            "text": text,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    ctx["mensajes"] = msgs[-30:]


def _get_or_create_active_session(
    db: Session, *, phone: str, motor_bot: str, reset_session: bool = False
) -> SesionWhatsAppHandoff:
    existing = db.scalar(
        select(SesionWhatsAppHandoff)
        .where(
            SesionWhatsAppHandoff.telefono_whatsapp == phone,
            SesionWhatsAppHandoff.estado_ticket.in_(("ABIERTO", "EN_ATENCION")),
        )
        .order_by(desc(SesionWhatsAppHandoff.updated_at))
    )
    if existing is not None and not reset_session:
        return existing

    if existing is not None and reset_session:
        existing.estado_ticket = "RESUELTO"
        db.add(existing)
        db.flush()

    initial_mode = "BOT_LLM" if motor_bot == "LLM" else "BOT_REGLAS"
    session = SesionWhatsAppHandoff(
        telefono_whatsapp=phone,
        modo_actual=initial_mode,
        resumen_contexto={
            "step": "AWAIT_DNI",
            "dni": None,
            "nombre": None,
            "motivo": None,
            "error_count": 0,
            "offered_slots": [],
            "pending_hold_id": None,
            "mensajes": [],
        },
        estado_ticket="ABIERTO",
        es_alerta_cancelacion_tardia=False,
    )
    db.add(session)
    db.flush()
    return session


def _extract_name_after_dni(message: str, dni: str) -> str | None:
    remainder = message.replace(dni, "").strip(" ,.-:;")
    letters = re.sub(r"[^A-Za-zÁÉÍÓÚáéíóúÑñÜü\s]", "", remainder).strip()
    if len(letters) >= 3 and len(letters.split()) >= 1:
        return re.sub(r"\s+", " ", letters).title()
    return None


def _menu_text(patient_name: str) -> str:
    return (
        f"Hola {patient_name}. Elegí una opción:\n"
        "1) Reservar turno\n"
        "2) Consultar mis turnos\n"
        "3) Cancelar un turno\n"
        "4) Confirmar asistencia\n"
        "0) Hablar con Recepción"
    )


def _format_slot_line(idx: int, slot: dict[str, Any]) -> str:
    dt = datetime.fromisoformat(str(slot["fecha_hora_inicio"])).astimezone(ARGENTINA_TZ)
    return f"{idx}) {dt.strftime('%d/%m %H:%M')} hs · {slot['profesional_nombre']} ({slot['especialidad']})"


def _transfer_to_handoff(
    db: Session,
    session: SesionWhatsAppHandoff,
    ctx: dict[str, Any],
    *,
    motivo: str,
    reply: str,
    late_cancel: bool = False,
) -> tuple[str, list[str]]:
    session.modo_actual = "HANDOFF_RECEPCION"
    session.estado_ticket = "ABIERTO"
    if late_cancel:
        session.es_alerta_cancelacion_tardia = True
    ctx["step"] = "HANDOFF"
    ctx["motivo"] = motivo
    _append_chat(ctx, sender="bot", text=reply)
    session.resumen_contexto = dict(ctx)
    db.add(session)
    db.commit()
    return reply, []


def _get_patient_upcoming_appointments(db: Session, patient_id: UUID) -> list[tuple[Turno, UsuarioInterno, Especialidad | None]]:
    now_utc = datetime.now(timezone.utc)
    rows = db.execute(
        select(Turno, UsuarioInterno, Especialidad)
        .join(UsuarioInterno, Turno.id_profesional == UsuarioInterno.id_usuario)
        .outerjoin(Especialidad, Turno.id_especialidad == Especialidad.id_especialidad)
        .where(
            Turno.id_paciente == patient_id,
            Turno.estado.in_(("RESERVADO", "CONFIRMADO")),
            Turno.fecha_hora_inicio >= now_utc - timedelta(hours=1),
        )
        .order_by(Turno.fecha_hora_inicio.asc())
        .limit(5)
    ).all()
    return [(t, p, e) for t, p, e in rows]


def _offer_available_slots(
    db: Session,
    ctx: dict[str, Any],
    *,
    specialty_hint: str | None = None,
    professional_hint: str | None = None,
) -> tuple[str, list[str]]:
    today_ar = datetime.now(ARGENTINA_TZ).date()
    slots = compute_available_slots(
        db,
        fecha_desde=today_ar,
        fecha_hasta=today_ar + timedelta(days=14),
        max_slots=20,
    )
    filtered = slots
    if specialty_hint:
        hint_l = specialty_hint.lower()
        by_spec = [s for s in filtered if hint_l in s.especialidad.lower()]
        if by_spec:
            filtered = by_spec
    if professional_hint:
        hint_p = professional_hint.lower()
        by_prof = [s for s in filtered if hint_p in s.profesional_nombre.lower()]
        if by_prof:
            filtered = by_prof

    top = filtered[:5]
    if not top:
        ctx["step"] = "MENU"
        ctx["offered_slots"] = []
        return "No hay horarios disponibles en los próximos 14 días. Escribí 0 para hablar con Recepción.", _MENU_OPTIONS

    serialized = [s.model_dump(mode="json") for s in top]
    ctx["offered_slots"] = serialized
    ctx["step"] = "SELECT_SLOT"
    lines = [_format_slot_line(i + 1, s) for i, s in enumerate(serialized)]
    reply = "Horarios disponibles (respondé con el número para bloquear 5 min):\n" + "\n".join(lines)
    return reply, [str(i + 1) for i in range(len(serialized))]


def _execute_slot_hold(
    db: Session,
    patient: Paciente,
    ctx: dict[str, Any],
    slot_index_1_based: int,
) -> tuple[str, list[str]]:
    offered: list[dict[str, Any]] = list(ctx.get("offered_slots", []))
    if slot_index_1_based < 1 or slot_index_1_based > len(offered):
        return "", []

    chosen = offered[slot_index_1_based - 1]
    try:
        held = create_public_hold(
            db,
            PublicHoldRequest(
                dni=patient.dni,
                nombre_completo=patient.nombre_completo,
                telefono_whatsapp=patient.telefono_whatsapp,
                id_profesional=UUID(str(chosen["id_profesional"])),
                id_especialidad=UUID(str(chosen["id_especialidad"])),
                fecha_hora_inicio=datetime.fromisoformat(str(chosen["fecha_hora_inicio"])),
                canal_origen="WHATSAPP",
            ),
        )
    except HTTPException as exc:
        if exc.status_code == 409:
            return _offer_available_slots(db, ctx)
        raise

    ctx["pending_hold_id"] = str(held.id_turno)
    ctx["step"] = "AWAIT_ATTACH_OR_CONFIRM"
    dt_ar = held.fecha_hora_inicio.astimezone(ARGENTINA_TZ)
    reply = (
        f"Bloqueamos tu horario por 5 minutos (RN-02): {dt_ar.strftime('%d/%m %H:%M')} hs "
        f"con {held.profesional_nombre}.\n"
        "Podés adjuntar orden médica/carnet (opcional, RF-07) o escribir OMITIR / CONFIRMAR para cerrar tu reserva."
    )
    return reply, ["OMITIR y confirmar", "CANCELAR"]


def _execute_cancel_flow(
    db: Session,
    session: SesionWhatsAppHandoff,
    patient: Paciente,
    ctx: dict[str, Any],
    *,
    reason_text: str,
) -> tuple[str, list[str], bool]:
    """Cancel next upcoming appointment respecting RN-06; returns (reply, options, handoff_triggered)."""
    upcoming = _get_patient_upcoming_appointments(db, patient.id_paciente)
    if not upcoming:
        ctx["step"] = "MENU"
        return "No tenés turnos activos próximos para cancelar.\n" + _menu_text(patient.nombre_completo), _MENU_OPTIONS, False

    target_turno, target_prof, _ = upcoming[0]
    res = cancel_public_appointment(
        db,
        target_turno.id_turno,
        PublicCancelRequest(dni=patient.dni, motivo=reason_text or "Cancelación por WhatsApp"),
        create_handoff=False,
    )
    if res.cancelled_automatically:
        ctx["step"] = "MENU"
        dt_ar = target_turno.fecha_hora_inicio.astimezone(ARGENTINA_TZ)
        reply = (
            f"Listo, cancelamos tu turno del {dt_ar.strftime('%d/%m %H:%M')} hs con {target_prof.nombre_completo} "
            f"y liberamos el horario (RN-06)."
        )
        return reply, _MENU_OPTIONS, False

    # RN-06 blocked automatic cancellation -> mark THIS session as handoff too (and keep preloaded context)
    reply, opts = _transfer_to_handoff(
        db,
        session,
        ctx,
        motivo=f"Cancelación tardía < límite RN-06 (turno {target_turno.id_turno})",
        reply=res.detail,
        late_cancel=True,
    )
    return reply, opts, True


def _execute_confirm_attendance(db: Session, patient: Paciente, ctx: dict[str, Any]) -> tuple[str, list[str]]:
    upcoming = _get_patient_upcoming_appointments(db, patient.id_paciente)
    reserved = [(t, p) for t, p, _ in upcoming if t.estado == "RESERVADO"]
    if not reserved:
        ctx["step"] = "MENU"
        return "No tenés turnos pendientes de confirmación de asistencia.", _MENU_OPTIONS

    t, prof = reserved[0]
    confirm_public_attendance(db, t.id_turno, PublicConfirmHoldRequest(dni=patient.dni))
    dt_ar = t.fecha_hora_inicio.astimezone(ARGENTINA_TZ)
    ctx["step"] = "MENU"
    return f"¡Asistencia confirmada! Te esperamos el {dt_ar.strftime('%d/%m %H:%M')} hs con {prof.nombre_completo}.", _MENU_OPTIONS


def _execute_consult_appointments(db: Session, patient: Paciente, ctx: dict[str, Any]) -> tuple[str, list[str]]:
    upcoming = _get_patient_upcoming_appointments(db, patient.id_paciente)
    ctx["step"] = "MENU"
    if not upcoming:
        return "No tenés turnos próximos agendados. Escribí 1 para reservar un nuevo turno.", _MENU_OPTIONS
    lines = []
    for t, prof, esp in upcoming:
        dt_ar = t.fecha_hora_inicio.astimezone(ARGENTINA_TZ)
        esp_txt = f" ({esp.nombre})" if esp else ""
        lines.append(f"• {dt_ar.strftime('%d/%m %H:%M')} hs · {prof.nombre_completo}{esp_txt} [{t.estado}]")
    return "Tus próximos turnos:\n" + "\n".join(lines), _MENU_OPTIONS


def process_incoming_whatsapp_message(
    db: Session,
    *,
    telefono_whatsapp: str,
    mensaje: str,
    reset_session: bool = False,
) -> WhatsAppOrchestratorResponse:
    """Execute full Diagrama 2 WhatsApp Hybrid Orchestrator flow (Design.md §6.2)."""
    phone = normalize_whatsapp_phone(telefono_whatsapp)
    clean_msg = sanitize_user_message(mensaje)
    params = get_or_create_parameters(db)
    session = _get_or_create_active_session(db, phone=phone, motor_bot=params.motor_bot, reset_session=reset_session)
    ctx: dict[str, Any] = dict(session.resumen_contexto or {})
    _append_chat(ctx, sender="paciente", text=clean_msg)

    guardrail_triggered = False
    fallback_triggered = False
    llm_usage: dict[str, Any] | None = None

    def _finish(reply_text: str, options: list[str], *, handoff: bool = False) -> WhatsAppOrchestratorResponse:
        if not handoff:
            _append_chat(ctx, sender="bot", text=reply_text)
            session.resumen_contexto = dict(ctx)
            db.add(session)
            db.commit()
            db.refresh(session)
        else:
            db.refresh(session)
        return WhatsAppOrchestratorResponse(
            id_sesion=session.id_sesion,
            telefono_whatsapp=session.telefono_whatsapp,
            modo_operacion=params.modo_whatsapp,  # type: ignore[arg-type]
            motor_configurado=params.motor_bot,  # type: ignore[arg-type]
            modo_actual=session.modo_actual,  # type: ignore[arg-type]
            estado_ticket=session.estado_ticket,  # type: ignore[arg-type]
            paciente_identificado=session.id_paciente is not None,
            paciente_nombre=ctx.get("nombre"),
            respuesta=reply_text,
            quick_options=options,
            handoff_triggered=handoff or session.modo_actual == "HANDOFF_RECEPCION",
            guardrail_triggered=guardrail_triggered,
            fallback_triggered=fallback_triggered,
            llm_usage=llm_usage,
        )

    # Already handed off to Reception? Append message and inform patient.
    if session.modo_actual == "HANDOFF_RECEPCION" and ctx.get("step") == "HANDOFF":
        return _finish(
            "Tu conversación ya está en la Bandeja de Recepción con tus datos cargados. En breve te responderán.",
            [],
        )

    # --- STEP 1: Mandatory Pre-identification (DNI + Name) crossing PACIENTES (RF-03) ---
    patient: Paciente | None = db.get(Paciente, session.id_paciente) if session.id_paciente else None
    if patient is None:
        step = ctx.get("step", "AWAIT_DNI")
        if step == "AWAIT_DNI":
            dni_match = _DNI_REGEX.search(clean_msg)
            if not dni_match:
                return _finish(
                    "¡Hola! Bienvenido a TurnosMed. Para comenzar (y antes de cualquier gestión o derivación), "
                    "ingresá tu número de DNI sin puntos.",
                    [],
                )
            dni = dni_match.group(1)
            ctx["dni"] = dni
            found = db.scalar(select(Paciente).where(Paciente.dni == dni))
            if found is not None:
                patient = found
                session.id_paciente = found.id_paciente
                ctx["nombre"] = found.nombre_completo
                ctx["step"] = "MENU"
                # If Admin configured RECEPCION-only mode, ask motivo or transfer immediately
                if params.modo_whatsapp == "RECEPCION":
                    reply, opts = _transfer_to_handoff(
                        db,
                        session,
                        ctx,
                        motivo="Atención en modo Solo Recepción",
                        reply=(
                            f"Gracias {found.nombre_completo} (DNI {dni}). Actualmente la atención se gestiona "
                            "directamente con Recepción. Ya transferimos tu ficha y conversación."
                        ),
                    )
                    return _finish(reply, opts, handoff=True)
                return _finish(_menu_text(found.nombre_completo), _MENU_OPTIONS)

            # New patient not yet in PACIENTES: check if name came in the same message
            extracted_name = _extract_name_after_dni(clean_msg, dni)
            if extracted_name:
                patient = Paciente(dni=dni, nombre_completo=extracted_name, telefono_whatsapp=phone)
                db.add(patient)
                db.flush()
                session.id_paciente = patient.id_paciente
                ctx["nombre"] = patient.nombre_completo
                ctx["step"] = "MENU"
                if params.modo_whatsapp == "RECEPCION":
                    reply, opts = _transfer_to_handoff(
                        db,
                        session,
                        ctx,
                        motivo="Alta y derivación en modo Solo Recepción",
                        reply=(
                            f"Gracias {patient.nombre_completo} (DNI {dni}). Registramos tus datos y "
                            "derivamos tu consulta a la Bandeja de Recepción."
                        ),
                    )
                    return _finish(reply, opts, handoff=True)
                return _finish(_menu_text(patient.nombre_completo), _MENU_OPTIONS)

            ctx["step"] = "AWAIT_NAME"
            return _finish(
                f"No encontramos el DNI {dni} en el padrón. Por favor indicanos tu Nombre y Apellido para identificarte.",
                [],
            )

        if step == "AWAIT_NAME":
            name_clean = re.sub(r"[^A-Za-zÁÉÍÓÚáéíóúÑñÜü\s]", "", clean_msg).strip()
            if len(name_clean) < 3:
                return _finish("Por favor ingresá un Nombre y Apellido válido (mínimo 3 letras).", [])
            dni = str(ctx.get("dni"))
            patient = Paciente(dni=dni, nombre_completo=name_clean.title(), telefono_whatsapp=phone)
            db.add(patient)
            db.flush()
            session.id_paciente = patient.id_paciente
            ctx["nombre"] = patient.nombre_completo
            ctx["step"] = "MENU"
            if params.modo_whatsapp == "RECEPCION":
                reply, opts = _transfer_to_handoff(
                    db,
                    session,
                    ctx,
                    motivo="Atención en modo Solo Recepción",
                    reply=(
                        f"Gracias {patient.nombre_completo} (DNI {dni}). Ya derivamos tu ficha pre-cargada a Recepción."
                    ),
                )
                return _finish(reply, opts, handoff=True)
            return _finish(_menu_text(patient.nombre_completo), _MENU_OPTIONS)

    assert patient is not None

    # --- STEP 2: Real-time Mode Check (RECEPCION forces immediate handoff with pre-identified patient) ---
    if params.modo_whatsapp == "RECEPCION":
        reply, opts = _transfer_to_handoff(
            db,
            session,
            ctx,
            motivo=clean_msg or "Modo Solo Recepción activo",
            reply=(
                f"{patient.nombre_completo}, el consultorio opera actualmente en modo Solo Recepción. "
                "Transferimos tu DNI, ficha y mensaje a la Bandeja de Recepción."
            ),
        )
        return _finish(reply, opts, handoff=True)

    lower_msg = clean_msg.lower()

    # Explicit request for Reception human handoff
    if lower_msg == "0" or any(kw in lower_msg for kw in _HANDOFF_KEYWORDS):
        reply, opts = _transfer_to_handoff(
            db,
            session,
            ctx,
            motivo=clean_msg,
            reply=(
                f"Perfecto {patient.nombre_completo}, derivamos tu caso a la Bandeja de Recepción "
                f"con tu DNI ({patient.dni}) y el historial de esta conversación."
            ),
        )
        return _finish(reply, opts, handoff=True)

    # --- STEP 3: Active Hold Confirmation / Optional Attachment (Step 5B of Diagrama 2) ---
    if ctx.get("step") == "AWAIT_ATTACH_OR_CONFIRM" and ctx.get("pending_hold_id"):
        hold_id = UUID(str(ctx["pending_hold_id"]))
        if any(w in lower_msg for w in ("omitir", "confirmar", "si", "sí", "listo", "ok")):
            try:
                confirmed = confirm_public_hold(db, hold_id, PublicConfirmHoldRequest(dni=patient.dni))
            except HTTPException as exc:
                ctx["pending_hold_id"] = None
                ctx["step"] = "MENU"
                if exc.status_code == 410:
                    return _finish(
                        "El bloqueo temporal de 5 minutos expiró (RN-02) y el horario se liberó. "
                        "Escribí 1 para elegir otro horario.",
                        _MENU_OPTIONS,
                    )
                raise
            ctx["pending_hold_id"] = None
            ctx["step"] = "MENU"
            dt_ar = confirmed.fecha_hora_inicio.astimezone(ARGENTINA_TZ)
            return _finish(
                f"¡Turno RESERVADO con éxito! Comprobante #{str(confirmed.id_turno)[:8].upper()} · "
                f"{dt_ar.strftime('%d/%m %H:%M')} hs con {confirmed.profesional_nombre}.",
                _MENU_OPTIONS,
            )
        if "cancel" in lower_msg or "no" == lower_msg:
            cancel_public_appointment(db, hold_id, PublicCancelRequest(dni=patient.dni, motivo="Abandono hold WA"))
            ctx["pending_hold_id"] = None
            ctx["step"] = "MENU"
            return _finish("Liberamos el horario bloqueado.\n" + _menu_text(patient.nombre_completo), _MENU_OPTIONS)

        if not detect_clinical_content(clean_msg) and not detect_prompt_injection(clean_msg):
            return _finish(
                "Tenés un horario pre-reservado pendiente de confirmación (bloqueo temporal de 5 minutos). "
                "Escribí OMITIR / CONFIRMAR para confirmar tu turno o CANCELAR para liberar el horario y elegir otro.",
                ["OMITIR y confirmar", "CANCELAR"],
            )

    # --- STEP 4: Slot Selection when slots were just offered ---
    if ctx.get("step") == "SELECT_SLOT" and clean_msg.isdigit():
        reply, opts = _execute_slot_hold(db, patient, ctx, int(clean_msg))
        if reply:
            ctx["error_count"] = 0
            return _finish(reply, opts)

    # --- STEP 5: Global RN-04 Clinical Guardrail & OWASP LLM01 Defense ---
    if detect_clinical_content(clean_msg):
        guardrail_triggered = True
        if params.motor_bot == "LLM":
            decision = analyze_message_with_llm(raw_message=clean_msg, anonymous_slots=[])
            llm_usage = decision.usage
        reply, opts = _transfer_to_handoff(
            db,
            session,
            ctx,
            motivo=f"Guardarraíl RN-04 (consulta clínica): {clean_msg}",
            reply=(
                "Por seguridad médica (RN-04), no podemos responder sobre síntomas, diagnósticos ni medicación "
                "ni acceder a tu historia clínica. Derivamos tu consulta a Recepción de inmediato."
            ),
        )
        return _finish(reply, opts, handoff=True)

    if detect_prompt_injection(clean_msg):
        guardrail_triggered = True
        if params.motor_bot == "LLM":
            decision = analyze_message_with_llm(raw_message=clean_msg, anonymous_slots=[])
            llm_usage = decision.usage
        reply, opts = _transfer_to_handoff(
            db,
            session,
            ctx,
            motivo="Guardarraíl OWASP LLM01 (intento de evasión de instrucciones)",
            reply=(
                "Solo podemos gestionar turnos administrativos por este canal. "
                "Derivamos tu conversación a Recepción."
            ),
        )
        return _finish(reply, opts, handoff=True)

    # --- STEP 6: Dynamic Engine Selection (ADMIN real-time switch: REGLAS vs LLM) ---
    use_rules_fallback = False
    if params.motor_bot == "LLM":
        session.modo_actual = "BOT_LLM"
        today_ar = datetime.now(ARGENTINA_TZ).date()
        avail = compute_available_slots(db, fecha_desde=today_ar, fecha_hasta=today_ar + timedelta(days=14), max_slots=10)
        avail_dicts = [s.model_dump(mode="json") for s in avail]
        decision = analyze_message_with_llm(raw_message=clean_msg, anonymous_slots=avail_dicts)
        guardrail_triggered = guardrail_triggered or decision.guardrail_triggered
        fallback_triggered = decision.fallback_triggered
        llm_usage = decision.usage

        if decision.guardrail_triggered or decision.intent == "DERIVAR":
            reply, opts = _transfer_to_handoff(
                db,
                session,
                ctx,
                motivo=decision.guardrail_reason or clean_msg,
                reply=decision.reply or "Derivamos tu caso a la Bandeja de Recepción.",
            )
            return _finish(reply, opts, handoff=True)

        if decision.fallback_triggered:
            use_rules_fallback = True
        else:
            if decision.intent == "RESERVAR":
                ctx["error_count"] = 0
                if decision.slot_index is not None:
                    ctx["offered_slots"] = avail_dicts[:10]
                    reply, opts = _execute_slot_hold(db, patient, ctx, decision.slot_index)
                    if reply:
                        return _finish(reply, opts)
                reply, opts = _offer_available_slots(
                    db,
                    ctx,
                    specialty_hint=decision.specialty_hint,
                    professional_hint=decision.professional_hint,
                )
                return _finish(reply, opts)
            if decision.intent == "CONSULTAR":
                ctx["error_count"] = 0
                reply, opts = _execute_consult_appointments(db, patient, ctx)
                return _finish(reply, opts)
            if decision.intent == "CANCELAR":
                ctx["error_count"] = 0
                reply, opts, is_handoff = _execute_cancel_flow(db, session, patient, ctx, reason_text=clean_msg)
                return _finish(reply, opts, handoff=is_handoff)
            if decision.intent == "CONFIRMAR":
                ctx["error_count"] = 0
                reply, opts = _execute_confirm_attendance(db, patient, ctx)
                return _finish(reply, opts)

            # LLM returned DESCONOCIDO -> track consecutive comprehension errors (>2 -> Handoff)
            err_count = int(ctx.get("error_count", 0)) + 1
            ctx["error_count"] = err_count
            if err_count > MAX_CONSECUTIVE_ERRORS:
                reply, opts = _transfer_to_handoff(
                    db,
                    session,
                    ctx,
                    motivo="Derivación automática tras >2 errores de comprensión (LLM)",
                    reply=(
                        "No logré comprender tu solicitud tras varios intentos. "
                        "Te derivo automáticamente a la Bandeja de Recepción con todo el historial."
                    ),
                )
                return _finish(reply, opts, handoff=True)
            return _finish(
                decision.reply or ("No pude entender tu pedido.\n" + _menu_text(patient.nombre_completo)),
                _MENU_OPTIONS,
            )

    # --- STEP 7: Deterministic Rules Engine (primary when motor_bot == REGLAS, or automatic fallback from LLM) ---
    session.modo_actual = "BOT_REGLAS"
    if lower_msg == "1" or "reserv" in lower_msg or "sacar turno" in lower_msg or "nuevo turno" in lower_msg:
        ctx["error_count"] = 0
        reply, opts = _offer_available_slots(db, ctx)
        if use_rules_fallback:
            reply = "(Modo contingencia por reglas activo)\n" + reply
        return _finish(reply, opts)

    if lower_msg == "2" or "consult" in lower_msg or "mis turnos" in lower_msg:
        ctx["error_count"] = 0
        reply, opts = _execute_consult_appointments(db, patient, ctx)
        return _finish(reply, opts)

    if lower_msg == "3" or "cancel" in lower_msg or "baja" in lower_msg:
        ctx["error_count"] = 0
        reply, opts, is_handoff = _execute_cancel_flow(db, session, patient, ctx, reason_text=clean_msg)
        return _finish(reply, opts, handoff=is_handoff)

    if lower_msg == "4" or "confirm" in lower_msg or "asist" in lower_msg:
        ctx["error_count"] = 0
        reply, opts = _execute_confirm_attendance(db, patient, ctx)
        return _finish(reply, opts)

    # Comprehension failure counter (>2 -> automatic Handoff to Reception)
    err_count = int(ctx.get("error_count", 0)) + 1
    ctx["error_count"] = err_count
    if err_count > MAX_CONSECUTIVE_ERRORS:
        reply, opts = _transfer_to_handoff(
            db,
            session,
            ctx,
            motivo="Derivación automática tras >2 errores de comprensión",
            reply=(
                "No pudimos procesar tu respuesta tras varios intentos. "
                "Derivamos tu consulta a la Bandeja de Recepción con tu ficha e historial."
            ),
        )
        return _finish(reply, opts, handoff=True)

    prefix = "(Asistente IA temporalmente no disponible; usando menú estructurado)\n" if use_rules_fallback else ""
    return _finish(prefix + "No reconocí esa opción.\n" + _menu_text(patient.nombre_completo), _MENU_OPTIONS)


# --- Bandeja de Derivaciones WhatsApp (Handoff — Exclusivo RECEPCIONISTA) ---


def _serialize_handoff_ticket(
    session: SesionWhatsAppHandoff,
    patient: Paciente | None,
    recep: UsuarioInterno | None,
) -> HandoffTicketResponse:
    return HandoffTicketResponse(
        id_sesion=session.id_sesion,
        id_paciente=session.id_paciente,
        paciente_dni=patient.dni if patient else session.resumen_contexto.get("dni"),
        paciente_nombre=patient.nombre_completo if patient else session.resumen_contexto.get("nombre"),
        telefono_whatsapp=session.telefono_whatsapp,
        modo_actual=session.modo_actual,  # type: ignore[arg-type]
        estado_ticket=session.estado_ticket,  # type: ignore[arg-type]
        es_alerta_cancelacion_tardia=session.es_alerta_cancelacion_tardia,
        id_recepcionista_asignado=session.id_recepcionista_asignado,
        recepcionista_nombre=recep.nombre_completo if recep else None,
        resumen_contexto=dict(session.resumen_contexto or {}),
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


def list_handoff_tickets(
    db: Session, *, estado_ticket: str | None = None
) -> list[HandoffTicketResponse]:
    stmt = (
        select(SesionWhatsAppHandoff, Paciente, UsuarioInterno)
        .outerjoin(Paciente, SesionWhatsAppHandoff.id_paciente == Paciente.id_paciente)
        .outerjoin(UsuarioInterno, SesionWhatsAppHandoff.id_recepcionista_asignado == UsuarioInterno.id_usuario)
        .where(SesionWhatsAppHandoff.modo_actual == "HANDOFF_RECEPCION")
        .order_by(
            desc(SesionWhatsAppHandoff.es_alerta_cancelacion_tardia),
            desc(SesionWhatsAppHandoff.updated_at),
        )
    )
    if estado_ticket:
        stmt = stmt.where(SesionWhatsAppHandoff.estado_ticket == estado_ticket)
    rows = db.execute(stmt).all()
    return [_serialize_handoff_ticket(s, p, r) for s, p, r in rows]


def take_handoff_ticket(db: Session, session_id: UUID, actor: UsuarioInterno) -> HandoffTicketResponse:
    session = db.get(SesionWhatsAppHandoff, session_id)
    if session is None or session.modo_actual != "HANDOFF_RECEPCION":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket de derivación no encontrado.")
    if session.estado_ticket == "RESUELTO":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="El ticket ya fue resuelto.")

    session.estado_ticket = "EN_ATENCION"
    session.id_recepcionista_asignado = actor.id_usuario
    db.add(session)
    db.commit()
    db.refresh(session)
    patient = db.get(Paciente, session.id_paciente) if session.id_paciente else None
    return _serialize_handoff_ticket(session, patient, actor)


def reply_handoff_ticket(
    db: Session, session_id: UUID, *, mensaje: str, actor: UsuarioInterno
) -> HandoffTicketResponse:
    session = db.get(SesionWhatsAppHandoff, session_id)
    if session is None or session.modo_actual != "HANDOFF_RECEPCION":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket de derivación no encontrado.")

    ctx = dict(session.resumen_contexto or {})
    clean = sanitize_user_message(mensaje)
    _append_chat(ctx, sender=f"recepcion:{actor.nombre_completo}", text=clean)
    session.resumen_contexto = ctx
    session.estado_ticket = "EN_ATENCION"
    if session.id_recepcionista_asignado is None:
        session.id_recepcionista_asignado = actor.id_usuario
    db.add(session)
    db.commit()
    db.refresh(session)

    send_meta_whatsapp_text(session.telefono_whatsapp, clean)

    patient = db.get(Paciente, session.id_paciente) if session.id_paciente else None
    assigned = db.get(UsuarioInterno, session.id_recepcionista_asignado) if session.id_recepcionista_asignado else None
    return _serialize_handoff_ticket(session, patient, assigned)


def resolve_handoff_ticket(
    db: Session, session_id: UUID, *, nota_resolucion: str | None, actor: UsuarioInterno
) -> HandoffTicketResponse:
    session = db.get(SesionWhatsAppHandoff, session_id)
    if session is None or session.modo_actual != "HANDOFF_RECEPCION":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket de derivación no encontrado.")

    ctx = dict(session.resumen_contexto or {})
    if nota_resolucion:
        ctx["nota_resolucion"] = nota_resolucion.strip()
    session.resumen_contexto = ctx
    session.estado_ticket = "RESUELTO"
    if session.id_recepcionista_asignado is None:
        session.id_recepcionista_asignado = actor.id_usuario
    db.add(session)
    db.commit()
    db.refresh(session)

    patient = db.get(Paciente, session.id_paciente) if session.id_paciente else None
    assigned = db.get(UsuarioInterno, session.id_recepcionista_asignado) if session.id_recepcionista_asignado else None
    return _serialize_handoff_ticket(session, patient, assigned)


# --- Recordatorios Automáticos Configurables (RF-04) ---


def dispatch_upcoming_reminders(db: Session, actor: UsuarioInterno) -> ReminderDispatchResponse:
    """Find RESERVADO appointments within configurable `horas_recordatorio_wa` window and dispatch WA reminders."""
    params = get_or_create_parameters(db)
    now_utc = datetime.now(timezone.utc)
    horizon_utc = now_utc + timedelta(hours=params.horas_recordatorio_wa)

    rows = db.execute(
        select(Turno, Paciente, UsuarioInterno)
        .join(Paciente, Turno.id_paciente == Paciente.id_paciente)
        .join(UsuarioInterno, Turno.id_profesional == UsuarioInterno.id_usuario)
        .where(
            Turno.estado == "RESERVADO",
            Turno.fecha_hora_inicio > now_utc,
            Turno.fecha_hora_inicio <= horizon_utc,
        )
        .order_by(Turno.fecha_hora_inicio.asc())
    ).all()

    dispatched: list[ReminderDispatchItem] = []
    for turno, patient, prof in rows:
        obs = turno.observaciones or ""
        if "[RECORDATORIO_WA_ENVIADO]" in obs:
            continue
        dt_ar = turno.fecha_hora_inicio.astimezone(ARGENTINA_TZ)
        msg = (
            f"Recordatorio TurnosMed: {patient.nombre_completo}, tenés turno el "
            f"{dt_ar.strftime('%d/%m %H:%M')} hs con {prof.nombre_completo}. "
            f"Respondé CONFIRMAR para confirmar o CANCELAR (límite {params.horas_limite_cancelacion_bot} hs antes, RN-06)."
        )
        sent_meta = send_meta_whatsapp_text(patient.telefono_whatsapp, msg)
        turno.observaciones = (f"{obs} [RECORDATORIO_WA_ENVIADO]").strip()
        db.add(turno)
        dispatched.append(
            ReminderDispatchItem(
                id_turno=turno.id_turno,
                id_paciente=patient.id_paciente,
                paciente_nombre=patient.nombre_completo,
                telefono_whatsapp=patient.telefono_whatsapp,
                fecha_hora_inicio=turno.fecha_hora_inicio,
                mensaje=msg,
                enviado_meta_api=sent_meta,
            )
        )

    record_audit_event(
        db,
        accion="DESPACHAR_RECORDATORIOS_WA",
        id_usuario=actor.id_usuario,
        metadata={
            "horas_recordatorio_wa": params.horas_recordatorio_wa,
            "recordatorios_despachados": len(dispatched),
        },
        commit=False,
    )
    db.commit()

    return ReminderDispatchResponse(
        horas_recordatorio_wa=params.horas_recordatorio_wa,
        total_enviados=len(dispatched),
        recordatorios=dispatched,
    )
