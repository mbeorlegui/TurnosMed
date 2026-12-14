"""Business services for `clinical_hce` (Phase 6: RF-06, RF-07, RN-03, RN-05, RN-08, CA-04, H-01).

Protected domain under Argentine Laws 25.326 and 26.529:
- Basal profile supports logical deactivation ONLY (`activo = false`), never physical DELETE.
- Closed evolutions (`CERRADA_INMUTABLE`) stamp the physician's license (`RN-03`) and admit Addenda only.
- Attachments validate MIME + magic bytes + <= 10 MB, live in private S3/MinIO, and download via 5m Signed URLs.
"""

from datetime import datetime, timezone
import re
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.storage import (
    delete_private_object,
    generate_presigned_download_url,
    upload_private_object,
)
from app.domains.clinical_hce.models import (
    DocumentoAdjunto,
    HistoriaClinicaEntrada,
    PacienteAlergia,
    PacienteAntecedente,
    PacienteMedicacionHabitual,
)
from app.domains.clinical_hce.schemas import (
    AdendaCreate,
    AlergiaCreate,
    AlergiaResponse,
    AntecedenteCreate,
    AntecedenteResponse,
    AutosaveTimeoutRequest,
    AutosaveTimeoutResponse,
    ClinicalDomainStatusResponse,
    DocumentoAdjuntoResponse,
    EvolucionDraftCreate,
    EvolucionDraftUpdate,
    EvolucionResponse,
    HCECompletaResponse,
    MedicacionCreate,
    MedicacionResponse,
    PacienteResumenHCE,
    SignedDownloadUrlResponse,
)
from app.domains.scheduling_whatsapp.models import Paciente, Turno
from app.domains.security_admin.models import UsuarioInterno
from app.domains.security_admin.service import logout_user, record_audit_event

MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024  # 10 MB (RF-07 / RN-05)
MAX_PUBLIC_ATTACHMENTS_PER_APPOINTMENT = 5
ALLOWED_MIME_TYPES: frozenset[str] = frozenset({"image/jpeg", "image/png", "application/pdf"})
_SEVERITY_ORDER: dict[str, int] = {"GRAVE_ANAFILAXIA": 0, "MODERADA": 1, "LEVE": 2}


def get_domain_status() -> ClinicalDomainStatusResponse:
    return ClinicalDomainStatusResponse(
        domain="clinical_hce",
        status="active",
        phase_ready="Fase 6 (Perfil Basal, Evoluciones Inmutables RN-03, Autoguardado H-01, Adendas y Adjuntos S3 RN-05)",
        responsibilities=[
            "Perfil Clínico Basal estructurado (Alergias, Antecedentes, Medicación) con borrado lógico",
            "Evoluciones episódicas inmutables (RN-03) + Adendas vinculadas y matrícula estampada",
            "Autoguardado en BORRADOR_PENDIENTE ante timeout 30m (H-01 / RN-08 / CA-04)",
            "Adjuntos privados en S3/MinIO (JPG/PNG/PDF <= 10 MB) con Signed URLs 5m y segregación RN-05",
        ],
        trust_boundary="Dominio HCE protegido (Leyes 25.326/26.529): bloqueado 403 para ADMIN, bot/LLM y Recepción sin ABAC.",
    )


def _get_patient_or_404(db: Session, patient_id: UUID) -> Paciente:
    patient = db.get(Paciente, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paciente no encontrado.")
    return patient


def _prof_names_map(db: Session, prof_ids: set[UUID]) -> dict[UUID, str]:
    if not prof_ids:
        return {}
    rows = db.execute(
        select(UsuarioInterno.id_usuario, UsuarioInterno.nombre_completo).where(
            UsuarioInterno.id_usuario.in_(prof_ids)
        )
    ).all()
    return {uid: name for uid, name in rows}


def _to_alergia_resp(a: PacienteAlergia, names: dict[UUID, str]) -> AlergiaResponse:
    return AlergiaResponse(
        id_alergia=a.id_alergia,
        id_paciente=a.id_paciente,
        alergeno=a.alergeno,
        tipo_alergia=a.tipo_alergia,  # type: ignore[arg-type]
        severidad=a.severidad,  # type: ignore[arg-type]
        reaccion_observada=a.reaccion_observada,
        fecha_registro=a.fecha_registro,
        id_profesional_registra=a.id_profesional_registra,
        profesional_registra_nombre=names.get(a.id_profesional_registra),
        activo=a.activo,
        id_profesional_desactiva=a.id_profesional_desactiva,
        fecha_desactivacion=a.fecha_desactivacion,
        updated_at=a.updated_at,
    )


def _to_antecedente_resp(a: PacienteAntecedente, names: dict[UUID, str]) -> AntecedenteResponse:
    return AntecedenteResponse(
        id_antecedente=a.id_antecedente,
        id_paciente=a.id_paciente,
        categoria=a.categoria,  # type: ignore[arg-type]
        descripcion=a.descripcion,
        fecha_aproximada=a.fecha_aproximada,
        observaciones=a.observaciones,
        fecha_registro=a.fecha_registro,
        id_profesional_registra=a.id_profesional_registra,
        profesional_registra_nombre=names.get(a.id_profesional_registra),
        activo=a.activo,
        id_profesional_desactiva=a.id_profesional_desactiva,
        fecha_desactivacion=a.fecha_desactivacion,
        updated_at=a.updated_at,
    )


def _to_medicacion_resp(m: PacienteMedicacionHabitual, names: dict[UUID, str]) -> MedicacionResponse:
    return MedicacionResponse(
        id_medicacion=m.id_medicacion,
        id_paciente=m.id_paciente,
        principio_activo_o_nombre=m.principio_activo_o_nombre,
        dosis_frecuencia=m.dosis_frecuencia,
        fecha_inicio=m.fecha_inicio,
        fecha_registro=m.fecha_registro,
        id_profesional_registra=m.id_profesional_registra,
        profesional_registra_nombre=names.get(m.id_profesional_registra),
        activo=m.activo,
        id_profesional_desactiva=m.id_profesional_desactiva,
        fecha_desactivacion=m.fecha_desactivacion,
        updated_at=m.updated_at,
    )


def _to_evolucion_resp(
    e: HistoriaClinicaEntrada,
    names: dict[UUID, str],
    adendas: list[EvolucionResponse] | None = None,
) -> EvolucionResponse:
    return EvolucionResponse(
        id_entrada=e.id_entrada,
        id_paciente=e.id_paciente,
        id_profesional=e.id_profesional,
        profesional_nombre=names.get(e.id_profesional),
        id_turno=e.id_turno,
        estado_entrada=e.estado_entrada,  # type: ignore[arg-type]
        motivo_consulta=e.motivo_consulta,
        evolucion_texto=e.evolucion_texto,
        matricula_profesional_firma=e.matricula_profesional_firma,
        id_entrada_padre=e.id_entrada_padre,
        fecha_hora_registro=e.fecha_hora_registro,
        updated_at=e.updated_at,
        adendas=adendas or [],
    )


# --- 1. Lectura Unificada y Auditada de HCE ---


def get_patient_hce(
    db: Session,
    *,
    patient_id: UUID,
    actor: UsuarioInterno,
    incluir_inactivos: bool = False,
) -> HCECompletaResponse:
    """Return full patient HCE (Basal + Drafts + Immutable Evolutions with Addenda + Clinical Attachments) & audit read."""
    patient = _get_patient_or_404(db, patient_id)

    alergias_stmt = select(PacienteAlergia).where(PacienteAlergia.id_paciente == patient_id)
    ant_stmt = select(PacienteAntecedente).where(PacienteAntecedente.id_paciente == patient_id)
    med_stmt = select(PacienteMedicacionHabitual).where(PacienteMedicacionHabitual.id_paciente == patient_id)
    if not incluir_inactivos:
        alergias_stmt = alergias_stmt.where(PacienteAlergia.activo.is_(True))
        ant_stmt = ant_stmt.where(PacienteAntecedente.activo.is_(True))
        med_stmt = med_stmt.where(PacienteMedicacionHabitual.activo.is_(True))

    alergias = list(db.scalars(alergias_stmt.order_by(desc(PacienteAlergia.fecha_registro))).all())
    antecedentes = list(db.scalars(ant_stmt.order_by(desc(PacienteAntecedente.fecha_registro))).all())
    medicaciones = list(db.scalars(med_stmt.order_by(desc(PacienteMedicacionHabitual.fecha_registro))).all())

    entradas = list(
        db.scalars(
            select(HistoriaClinicaEntrada)
            .where(HistoriaClinicaEntrada.id_paciente == patient_id)
            .order_by(desc(HistoriaClinicaEntrada.fecha_hora_registro))
        ).all()
    )
    adjuntos_clinicos = list(
        db.scalars(
            select(DocumentoAdjunto)
            .where(DocumentoAdjunto.id_paciente == patient_id, DocumentoAdjunto.categoria == "CLINICO")
            .order_by(desc(DocumentoAdjunto.created_at))
        ).all()
    )

    prof_ids: set[UUID] = set()
    for a in alergias:
        prof_ids.add(a.id_profesional_registra)
    for ant in antecedentes:
        prof_ids.add(ant.id_profesional_registra)
    for m in medicaciones:
        prof_ids.add(m.id_profesional_registra)
    for e in entradas:
        prof_ids.add(e.id_profesional)
    names = _prof_names_map(db, prof_ids)

    alergia_resps = [_to_alergia_resp(a, names) for a in alergias]
    active_banner = sorted(
        [a for a in alergia_resps if a.activo],
        key=lambda item: _SEVERITY_ORDER.get(item.severidad, 99),
    )

    # Nest addenda under their parent closed evolution
    adendas_by_parent: dict[UUID, list[EvolucionResponse]] = {}
    drafts: list[EvolucionResponse] = []
    root_closed: list[HistoriaClinicaEntrada] = []

    for ent in entradas:
        if ent.estado_entrada == "BORRADOR_PENDIENTE":
            drafts.append(_to_evolucion_resp(ent, names))
        elif ent.id_entrada_padre is not None:
            adendas_by_parent.setdefault(ent.id_entrada_padre, []).append(_to_evolucion_resp(ent, names))
        else:
            root_closed.append(ent)

    evoluciones = [
        _to_evolucion_resp(
            e,
            names,
            adendas=sorted(adendas_by_parent.get(e.id_entrada, []), key=lambda x: x.fecha_hora_registro),
        )
        for e in root_closed
    ]

    solo_lectura = actor.rol != "MEDICO"
    record_audit_event(
        db,
        accion="LEER_HCE",
        id_usuario=actor.id_usuario,
        id_paciente=patient.id_paciente,
        metadata={"rol": actor.rol, "solo_lectura": solo_lectura},
    )

    return HCECompletaResponse(
        solo_lectura=solo_lectura,
        paciente=PacienteResumenHCE(
            id_paciente=patient.id_paciente,
            dni=patient.dni,
            nombre_completo=patient.nombre_completo,
            obra_social_prepaga=patient.obra_social_prepaga,
            nro_afiliado=patient.nro_afiliado,
        ),
        tiene_alergia_grave=any(a.severidad == "GRAVE_ANAFILAXIA" for a in active_banner),
        banner_alergias=active_banner,
        alergias=alergia_resps,
        antecedentes=[_to_antecedente_resp(a, names) for a in antecedentes],
        medicacion_habitual=[_to_medicacion_resp(m, names) for m in medicaciones],
        borradores_pendientes=drafts,
        evoluciones=evoluciones,
        adjuntos_clinicos=[DocumentoAdjuntoResponse.model_validate(d) for d in adjuntos_clinicos],
    )


# --- 2. Perfil Basal — Escritura y Borrado Lógico (Exclusivo MEDICO) ---


def create_allergy(
    db: Session, *, patient_id: UUID, payload: AlergiaCreate, actor: UsuarioInterno
) -> AlergiaResponse:
    _get_patient_or_404(db, patient_id)
    item = PacienteAlergia(
        id_paciente=patient_id,
        alergeno=payload.alergeno.strip(),
        tipo_alergia=payload.tipo_alergia,
        severidad=payload.severidad,
        reaccion_observada=payload.reaccion_observada.strip() if payload.reaccion_observada else None,
        id_profesional_registra=actor.id_usuario,
        activo=True,
    )
    db.add(item)
    db.flush()
    record_audit_event(
        db,
        accion="CREAR_ALERGIA",
        id_usuario=actor.id_usuario,
        id_paciente=patient_id,
        metadata={"severidad": item.severidad, "tipo_alergia": item.tipo_alergia},
    )
    db.refresh(item)
    return _to_alergia_resp(item, {actor.id_usuario: actor.nombre_completo})


def deactivate_allergy(db: Session, *, alergia_id: UUID, actor: UsuarioInterno) -> AlergiaResponse:
    item = db.get(PacienteAlergia, alergia_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alergia no encontrada.")
    if not item.activo:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="El registro ya estaba desactivado.")

    item.activo = False
    item.id_profesional_desactiva = actor.id_usuario
    item.fecha_desactivacion = datetime.now(timezone.utc)
    db.add(item)
    record_audit_event(
        db,
        accion="DESACTIVAR_ALERGIA",
        id_usuario=actor.id_usuario,
        id_paciente=item.id_paciente,
        metadata={"id_alergia": str(item.id_alergia)},
    )
    db.refresh(item)
    names = _prof_names_map(db, {item.id_profesional_registra})
    return _to_alergia_resp(item, names)


def create_antecedent(
    db: Session, *, patient_id: UUID, payload: AntecedenteCreate, actor: UsuarioInterno
) -> AntecedenteResponse:
    _get_patient_or_404(db, patient_id)
    item = PacienteAntecedente(
        id_paciente=patient_id,
        categoria=payload.categoria,
        descripcion=payload.descripcion.strip(),
        fecha_aproximada=payload.fecha_aproximada.strip() if payload.fecha_aproximada else None,
        observaciones=payload.observaciones.strip() if payload.observaciones else None,
        id_profesional_registra=actor.id_usuario,
        activo=True,
    )
    db.add(item)
    db.flush()
    record_audit_event(
        db,
        accion="CREAR_ANTECEDENTE",
        id_usuario=actor.id_usuario,
        id_paciente=patient_id,
        metadata={"categoria": item.categoria},
    )
    db.refresh(item)
    return _to_antecedente_resp(item, {actor.id_usuario: actor.nombre_completo})


def deactivate_antecedent(db: Session, *, antecedente_id: UUID, actor: UsuarioInterno) -> AntecedenteResponse:
    item = db.get(PacienteAntecedente, antecedente_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Antecedente no encontrado.")
    if not item.activo:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="El antecedente ya estaba desactivado.")

    item.activo = False
    item.id_profesional_desactiva = actor.id_usuario
    item.fecha_desactivacion = datetime.now(timezone.utc)
    db.add(item)
    record_audit_event(
        db,
        accion="DESACTIVAR_ANTECEDENTE",
        id_usuario=actor.id_usuario,
        id_paciente=item.id_paciente,
        metadata={"id_antecedente": str(item.id_antecedente)},
    )
    db.refresh(item)
    names = _prof_names_map(db, {item.id_profesional_registra})
    return _to_antecedente_resp(item, names)


def create_medication(
    db: Session, *, patient_id: UUID, payload: MedicacionCreate, actor: UsuarioInterno
) -> MedicacionResponse:
    _get_patient_or_404(db, patient_id)
    item = PacienteMedicacionHabitual(
        id_paciente=patient_id,
        principio_activo_o_nombre=payload.principio_activo_o_nombre.strip(),
        dosis_frecuencia=payload.dosis_frecuencia.strip(),
        fecha_inicio=payload.fecha_inicio,
        id_profesional_registra=actor.id_usuario,
        activo=True,
    )
    db.add(item)
    db.flush()
    record_audit_event(
        db,
        accion="CREAR_MEDICACION",
        id_usuario=actor.id_usuario,
        id_paciente=patient_id,
        metadata={"id_medicacion": str(item.id_medicacion)},
    )
    db.refresh(item)
    return _to_medicacion_resp(item, {actor.id_usuario: actor.nombre_completo})


def deactivate_medication(db: Session, *, medicacion_id: UUID, actor: UsuarioInterno) -> MedicacionResponse:
    item = db.get(PacienteMedicacionHabitual, medicacion_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicación habitual no encontrada.")
    if not item.activo:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="La medicación ya estaba desactivada.")

    item.activo = False
    item.id_profesional_desactiva = actor.id_usuario
    item.fecha_desactivacion = datetime.now(timezone.utc)
    db.add(item)
    record_audit_event(
        db,
        accion="DESACTIVAR_MEDICACION",
        id_usuario=actor.id_usuario,
        id_paciente=item.id_paciente,
        metadata={"id_medicacion": str(item.id_medicacion)},
    )
    db.refresh(item)
    names = _prof_names_map(db, {item.id_profesional_registra})
    return _to_medicacion_resp(item, names)


# --- 3. Evoluciones Episódicas, Autoguardado H-01, Cierre Inmutable RN-03 y Adendas ---


def create_evolution_draft(
    db: Session, *, patient_id: UUID, payload: EvolucionDraftCreate, actor: UsuarioInterno
) -> EvolucionResponse:
    _get_patient_or_404(db, patient_id)
    if payload.id_turno is not None:
        turno = db.get(Turno, payload.id_turno)
        if turno is None or turno.id_paciente != patient_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El turno indicado no corresponde al paciente.")

    entry = HistoriaClinicaEntrada(
        id_paciente=patient_id,
        id_profesional=actor.id_usuario,
        id_turno=payload.id_turno,
        estado_entrada="BORRADOR_PENDIENTE",
        motivo_consulta=payload.motivo_consulta.strip(),
        evolucion_texto=payload.evolucion_texto.strip(),
        matricula_profesional_firma=None,
    )
    db.add(entry)
    db.flush()
    record_audit_event(
        db,
        accion="GUARDAR_BORRADOR_HCE",
        id_usuario=actor.id_usuario,
        id_paciente=patient_id,
        metadata={"id_entrada": str(entry.id_entrada)},
    )
    db.refresh(entry)
    return _to_evolucion_resp(entry, {actor.id_usuario: actor.nombre_completo})


def update_evolution_draft(
    db: Session, *, entrada_id: UUID, payload: EvolucionDraftUpdate, actor: UsuarioInterno
) -> EvolucionResponse:
    entry = db.get(HistoriaClinicaEntrada, entrada_id)
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evolución clínica no encontrada.")
    if entry.estado_entrada == "CERRADA_INMUTABLE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="RN-03: No se permite modificar una evolución cerrada (CERRADA_INMUTABLE). Registrá una Adenda.",
        )
    if entry.id_profesional != actor.id_usuario:
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=actor.id_usuario,
            id_paciente=entry.id_paciente,
            metadata={"rol": actor.rol, "id_entrada": str(entry.id_entrada), "reason": "BUG-23 cross-doctor draft edit blocked"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el profesional autor del borrador puede editarlo (Ley 26.529).",
        )

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if isinstance(v, str):
            setattr(entry, k, v.strip())
    db.add(entry)
    record_audit_event(
        db,
        accion="ACTUALIZAR_BORRADOR_HCE",
        id_usuario=actor.id_usuario,
        id_paciente=entry.id_paciente,
        metadata={"id_entrada": str(entry.id_entrada)},
        commit=False,
    )
    db.commit()
    db.refresh(entry)
    names = _prof_names_map(db, {entry.id_profesional})
    return _to_evolucion_resp(entry, names)


def autosave_evolution_on_timeout(
    db: Session, *, patient_id: UUID, payload: AutosaveTimeoutRequest, actor: UsuarioInterno
) -> AutosaveTimeoutResponse:
    """H-01 / RN-08 / CA-04: Persist unsaved evolution as BORRADOR_PENDIENTE and close session cleanly."""
    _get_patient_or_404(db, patient_id)

    entry: HistoriaClinicaEntrada | None = None
    if payload.id_entrada is not None:
        entry = db.get(HistoriaClinicaEntrada, payload.id_entrada)
        if entry is None or entry.id_paciente != patient_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Borrador no encontrado.")
        if entry.estado_entrada == "CERRADA_INMUTABLE":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="RN-03: La evolución ya está cerrada e inmutable.",
            )
        if entry.id_profesional != actor.id_usuario:
            record_audit_event(
                db,
                accion="INTENTO_403",
                id_usuario=actor.id_usuario,
                id_paciente=entry.id_paciente,
                metadata={"rol": actor.rol, "id_entrada": str(entry.id_entrada), "reason": "BUG-23 cross-doctor draft autosave blocked"},
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Solo el profesional autor del borrador puede autoguardarlo (Ley 26.529).",
            )
        entry.motivo_consulta = payload.motivo_consulta.strip()
        entry.evolucion_texto = payload.evolucion_texto.strip()
    else:
        if payload.id_turno is not None:
            turno = db.get(Turno, payload.id_turno)
            if turno is None or turno.id_paciente != patient_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="El turno indicado no corresponde al paciente.",
                )
        entry = HistoriaClinicaEntrada(
            id_paciente=patient_id,
            id_profesional=actor.id_usuario,
            id_turno=payload.id_turno,
            estado_entrada="BORRADOR_PENDIENTE",
            motivo_consulta=payload.motivo_consulta.strip(),
            evolucion_texto=payload.evolucion_texto.strip(),
            matricula_profesional_firma=None,
        )

    db.add(entry)
    db.flush()
    record_audit_event(
        db,
        accion="AUTOGUARDADO_TIMEOUT_H01",
        id_usuario=actor.id_usuario,
        id_paciente=patient_id,
        metadata={"id_entrada": str(entry.id_entrada), "cerrar_sesion": payload.cerrar_sesion},
        commit=False,
    )
    db.commit()
    db.refresh(entry)

    if payload.cerrar_sesion and actor.ultima_actividad is not None:
        logout_user(db, actor)

    return AutosaveTimeoutResponse(
        entrada=_to_evolucion_resp(entry, {actor.id_usuario: actor.nombre_completo}),
        sesion_cerrada=payload.cerrar_sesion,
        detail=(
            "H-01 / CA-04: Evolución guardada automáticamente en BORRADOR_PENDIENTE y sesión cerrada por inactividad. "
            "Al reingresar hoy (sin repetir 2FA) podrás recuperar tu borrador."
            if payload.cerrar_sesion
            else "Borrador guardado automáticamente en BORRADOR_PENDIENTE."
        ),
    )


def close_evolution_immutable(
    db: Session, *, entrada_id: UUID, actor: UsuarioInterno
) -> EvolucionResponse:
    """RN-03: Sign & close evolution permanently, stamping physician's matricula and finalizing linked appointment."""
    entry = db.get(HistoriaClinicaEntrada, entrada_id)
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evolución clínica no encontrada.")
    if entry.estado_entrada == "CERRADA_INMUTABLE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La evolución ya se encuentra cerrada e inmutable (RN-03).",
        )
    if not actor.numero_matricula:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="RN-07: Matrícula profesional requerida.")
    if entry.id_profesional != actor.id_usuario:
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=actor.id_usuario,
            id_paciente=entry.id_paciente,
            metadata={"rol": actor.rol, "id_entrada": str(entry.id_entrada), "reason": "BUG-23 cross-doctor draft close blocked"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el profesional autor del borrador puede firmarlo y cerrarlo (Ley 26.529).",
        )

    entry.estado_entrada = "CERRADA_INMUTABLE"
    entry.matricula_profesional_firma = actor.numero_matricula
    db.add(entry)

    # Sync linked appointment EN_ATENCION -> FINALIZADO (Design.md §6.1)
    if entry.id_turno is not None:
        turno = db.get(Turno, entry.id_turno)
        if turno is not None and turno.estado == "EN_ATENCION":
            turno.estado = "FINALIZADO"
            db.add(turno)

    record_audit_event(
        db,
        accion="CERRAR_EVOLUCION_INMUTABLE",
        id_usuario=actor.id_usuario,
        id_paciente=entry.id_paciente,
        metadata={"id_entrada": str(entry.id_entrada), "matricula": actor.numero_matricula},
        commit=False,
    )
    db.commit()
    db.refresh(entry)
    names = _prof_names_map(db, {entry.id_profesional})
    return _to_evolucion_resp(entry, names)


def create_evolution_addendum(
    db: Session, *, parent_entrada_id: UUID, payload: AdendaCreate, actor: UsuarioInterno
) -> EvolucionResponse:
    """RN-03: Append immutable addendum linked to a closed evolution via `id_entrada_padre`."""
    parent = db.get(HistoriaClinicaEntrada, parent_entrada_id)
    if parent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evolución padre no encontrada.")
    if parent.estado_entrada != "CERRADA_INMUTABLE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Solo se pueden crear Adendas sobre evoluciones cerradas (CERRADA_INMUTABLE). Editá el borrador directamente.",
        )
    if not actor.numero_matricula:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="RN-07: Matrícula profesional requerida.")

    root_parent_id = parent.id_entrada_padre or parent.id_entrada
    addendum = HistoriaClinicaEntrada(
        id_paciente=parent.id_paciente,
        id_profesional=actor.id_usuario,
        id_turno=parent.id_turno,
        estado_entrada="CERRADA_INMUTABLE",
        motivo_consulta=payload.motivo_consulta.strip(),
        evolucion_texto=payload.evolucion_texto.strip(),
        matricula_profesional_firma=actor.numero_matricula,
        id_entrada_padre=root_parent_id,
    )
    db.add(addendum)
    db.flush()
    record_audit_event(
        db,
        accion="CREAR_ADENDA_HCE",
        id_usuario=actor.id_usuario,
        id_paciente=parent.id_paciente,
        metadata={
            "id_entrada": str(addendum.id_entrada),
            "id_entrada_padre": str(root_parent_id),
            "matricula": actor.numero_matricula,
        },
        commit=False,
    )
    db.commit()
    db.refresh(addendum)
    return _to_evolucion_resp(addendum, {actor.id_usuario: actor.nombre_completo})


# --- 4. Documentos Adjuntos Opcionales y Segregados (RF-07 / RN-05) ---


def _validate_file_payload(content: bytes, content_type: str | None) -> str:
    mime = (content_type or "").split(";")[0].strip().lower()
    if mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="RN-05: Formato no permitido. Solo se aceptan archivos JPG, PNG o PDF.",
        )

    size = len(content)
    if size == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El archivo está vacío.")
    if size > MAX_ATTACHMENT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="RN-05: El archivo supera el tamaño máximo permitido de 10 MB.",
        )

    # Magic bytes verification prevents spoofed Content-Type headers
    if mime == "image/jpeg" and not content.startswith(b"\xff\xd8\xff"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El contenido binario no corresponde a un JPG válido.")
    if mime == "image/png" and not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El contenido binario no corresponde a un PNG válido.")
    if mime == "application/pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El contenido binario no corresponde a un PDF válido.")

    return mime


def _sanitize_filename(raw_name: str | None, mime: str) -> str:
    ext_map = {"image/jpeg": ".jpg", "image/png": ".png", "application/pdf": ".pdf"}
    base = (raw_name or f"adjunto{ext_map[mime]}").strip()
    base = base.replace("\\", "/").split("/")[-1]
    clean = re.sub(r"[^A-Za-z0-9._-]", "_", base)[:180]
    return clean or f"adjunto{ext_map[mime]}"


def upload_attachment(
    db: Session,
    *,
    patient_id: UUID,
    turno_id: UUID | None,
    categoria: str,
    filename: str | None,
    content_type: str | None,
    content: bytes,
    canal: str,
    actor: UsuarioInterno | None = None,
) -> DocumentoAdjuntoResponse:
    patient = _get_patient_or_404(db, patient_id)
    if categoria not in ("ADMINISTRATIVO", "CLINICO"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Categoría inválida (ADMINISTRATIVO | CLINICO).")

    if turno_id is not None:
        turno = db.get(Turno, turno_id)
        if turno is None or turno.id_paciente != patient_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El turno no pertenece al paciente.")

    # Internal staff role check: only MEDICO can upload CLINICO attachments internally
    if actor is not None and categoria == "CLINICO" and actor.rol != "MEDICO":
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=actor.id_usuario,
            id_paciente=patient_id,
            metadata={"rol": actor.rol, "reason": "RN-05 clinical attachment upload requires MEDICO"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="RN-05: Solo un MEDICO puede cargar adjuntos clínicos directamente en la HCE.",
        )

    mime = _validate_file_payload(content, content_type)
    safe_name = _sanitize_filename(filename, mime)
    doc_id = uuid4()
    folder = "clinical" if categoria == "CLINICO" else "admin"
    object_key = f"patients/{patient.id_paciente}/{folder}/{doc_id}_{safe_name}"

    cfg = get_settings()
    try:
        upload_private_object(
            bucket=cfg.s3_bucket_attachments,
            key=object_key,
            data=content,
            content_type=mime,
            settings=cfg,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No se pudo almacenar el archivo en Object Storage privado.",
        ) from exc

    doc = DocumentoAdjunto(
        id_documento=doc_id,
        id_paciente=patient.id_paciente,
        id_turno=turno_id,
        categoria=categoria,
        nombre_archivo_original=safe_name,
        mime_type=mime,
        tamano_bytes=len(content),
        ruta_storage_privado=object_key,
        subido_por_canal=canal,
    )
    db.add(doc)
    try:
        record_audit_event(
            db,
            accion="SUBIR_ADJUNTO_CLINICO" if categoria == "CLINICO" else "SUBIR_ADJUNTO_ADMIN",
            id_usuario=actor.id_usuario if actor else None,
            id_paciente=patient.id_paciente,
            metadata={"id_documento": str(doc_id), "categoria": categoria, "mime_type": mime, "canal": canal},
            commit=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        try:
            delete_private_object(bucket=cfg.s3_bucket_attachments, key=object_key, settings=cfg)
        except Exception:
            pass
        raise

    db.refresh(doc)
    return DocumentoAdjuntoResponse.model_validate(doc)


def upload_public_appointment_attachment(
    db: Session,
    *,
    turno_id: UUID,
    dni: str,
    categoria: str,
    filename: str | None,
    content_type: str | None,
    content: bytes,
    canal: str = "WEB",
) -> DocumentoAdjuntoResponse:
    """Optional attachment upload during public Web/WhatsApp booking (RF-07 / RN-05)."""
    if categoria != "ADMINISTRATIVO":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="RN-05: El canal público solo permite adjuntos administrativos (carnet, DNI u orden médica).",
        )
    turno = db.get(Turno, turno_id)
    if turno is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Turno no encontrado.")
    if turno.estado not in ("SOLICITADO", "RESERVADO", "CONFIRMADO"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Solo se pueden adjuntar documentos a turnos vigentes (estado actual: {turno.estado}).",
        )
    if turno.estado == "SOLICITADO" and turno.bloqueo_expira_en is not None:
        exp_dt = turno.bloqueo_expira_en
        if exp_dt.tzinfo is None:
            exp_dt = exp_dt.replace(tzinfo=timezone.utc)
        if exp_dt <= datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="El bloqueo temporal de 5 minutos expiró (RN-02).",
            )
    patient = _get_patient_or_404(db, turno.id_paciente)
    clean_dni = "".join(ch for ch in dni if ch.isdigit())
    if patient.dni != clean_dni:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="El DNI no corresponde al titular del turno.")

    existing_count = (
        db.scalar(
            select(func.count())
            .select_from(DocumentoAdjunto)
            .where(DocumentoAdjunto.id_turno == turno.id_turno)
        )
        or 0
    )
    if existing_count >= MAX_PUBLIC_ATTACHMENTS_PER_APPOINTMENT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Se alcanzó el máximo de {MAX_PUBLIC_ATTACHMENTS_PER_APPOINTMENT} adjuntos por turno.",
        )

    return upload_attachment(
        db,
        patient_id=patient.id_paciente,
        turno_id=turno.id_turno,
        categoria="ADMINISTRATIVO",
        filename=filename,
        content_type=content_type,
        content=content,
        canal=canal if canal in ("WEB", "WHATSAPP") else "WEB",
        actor=None,
    )


def _has_hce_read_permission(user: UsuarioInterno) -> bool:
    return (user.rol == "MEDICO" and bool(user.numero_matricula)) or (
        user.rol == "RECEPCIONISTA" and user.permiso_hce_especial
    )


def list_patient_attachments(
    db: Session,
    *,
    patient_id: UUID,
    actor: UsuarioInterno,
    categoria: str | None = None,
) -> list[DocumentoAdjuntoResponse]:
    """List attachments enforcing RN-05 segregation: ADMINISTRATIVO (Reception+Doctor) vs CLINICO (HCE permission only)."""
    _get_patient_or_404(db, patient_id)
    can_read_clinical = _has_hce_read_permission(actor)

    if categoria == "CLINICO" and not can_read_clinical:
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=actor.id_usuario,
            id_paciente=patient_id,
            metadata={"rol": actor.rol, "reason": "RN-05 clinical attachments require HCE permission"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="RN-05: Los adjuntos clínicos requieren permiso de HCE.",
        )

    stmt = (
        select(DocumentoAdjunto)
        .where(DocumentoAdjunto.id_paciente == patient_id)
        .order_by(desc(DocumentoAdjunto.created_at))
    )
    if categoria:
        stmt = stmt.where(DocumentoAdjunto.categoria == categoria)
    elif not can_read_clinical:
        stmt = stmt.where(DocumentoAdjunto.categoria == "ADMINISTRATIVO")

    docs = list(db.scalars(stmt).all())
    return [DocumentoAdjuntoResponse.model_validate(d) for d in docs]


def get_attachment_signed_download_url(
    db: Session, *, document_id: UUID, actor: UsuarioInterno
) -> SignedDownloadUrlResponse:
    """Issue a 5-minute presigned S3/MinIO URL enforcing RN-05 segregation and auditing clinical downloads."""
    doc = db.get(DocumentoAdjunto, document_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Documento adjunto no encontrado.")

    if doc.categoria == "CLINICO" and not _has_hce_read_permission(actor):
        record_audit_event(
            db,
            accion="INTENTO_403",
            id_usuario=actor.id_usuario,
            id_paciente=doc.id_paciente,
            metadata={"rol": actor.rol, "id_documento": str(doc.id_documento), "reason": "RN-05 clinical download blocked"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="RN-05: Acceso denegado. Descarga de estudios clínicos reservada a permisos de HCE.",
        )

    cfg = get_settings()
    url, ttl = generate_presigned_download_url(
        bucket=cfg.s3_bucket_attachments,
        key=doc.ruta_storage_privado,
        filename=doc.nombre_archivo_original,
        settings=cfg,
    )

    record_audit_event(
        db,
        accion="DESCARGAR_ADJUNTO_CLINICO" if doc.categoria == "CLINICO" else "DESCARGAR_ADJUNTO_ADMIN",
        id_usuario=actor.id_usuario,
        id_paciente=doc.id_paciente,
        metadata={"rol": actor.rol, "id_documento": str(doc.id_documento), "categoria": doc.categoria},
    )

    return SignedDownloadUrlResponse(
        id_documento=doc.id_documento,
        categoria=doc.categoria,  # type: ignore[arg-type]
        nombre_archivo_original=doc.nombre_archivo_original,
        mime_type=doc.mime_type,
        signed_url=url,
        expires_in_seconds=ttl,
    )
