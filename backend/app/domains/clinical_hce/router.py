from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status

from app.domains.clinical_hce.schemas import (
    AdendaCreate,
    AlergiaCreate,
    AlergiaResponse,
    AntecedenteCreate,
    AntecedenteResponse,
    AutosaveTimeoutRequest,
    AutosaveTimeoutResponse,
    CategoriaDocumento,
    ClinicalDomainStatusResponse,
    DocumentoAdjuntoResponse,
    EvolucionDraftCreate,
    EvolucionDraftUpdate,
    EvolucionResponse,
    HCECompletaResponse,
    MedicacionCreate,
    MedicacionResponse,
    SignedDownloadUrlResponse,
)
from app.domains.clinical_hce.service import (
    MAX_ATTACHMENT_BYTES,
    autosave_evolution_on_timeout,
    close_evolution_immutable,
    create_allergy,
    create_antecedent,
    create_evolution_addendum,
    create_evolution_draft,
    create_medication,
    deactivate_allergy,
    deactivate_antecedent,
    deactivate_medication,
    get_attachment_signed_download_url,
    get_domain_status,
    get_patient_hce,
    list_patient_attachments,
    update_evolution_draft,
    upload_attachment,
    upload_public_appointment_attachment,
)
from app.domains.security_admin.dependencies import (
    DbSession,
    HCEAutosaveTimeoutUser,
    HCEReadUser,
    HCEWriteUser,
    OperationalAgendaUser,
)

TAG_CLINICAL = "Dominio 3 · Historia Clínica Electrónica (clinical_hce)"

router = APIRouter(tags=[TAG_CLINICAL])


async def _read_attachment_bounded(upload: UploadFile) -> bytes:
    """BUG-29 / OWASP API4: Read upload in 64KB chunks and abort immediately with 413 if > 10 MB."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_ATTACHMENT_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="RN-05: El archivo supera el tamaño máximo permitido de 10 MB.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.get(
    "/api/v1/clinical/status",
    response_model=ClinicalDomainStatusResponse,
    summary="Estado estructural del dominio clinical_hce",
)
def clinical_domain_status() -> ClinicalDomainStatusResponse:
    return get_domain_status()


# --- 1. HCE Unificada (Solo Lectura Auditada para Autorizados HCE; Lectura/Escritura para Médicos) ---


@router.get(
    "/api/v1/clinical/patients/{patient_id}/hce",
    response_model=HCECompletaResponse,
    summary="Obtener HCE unificada (Banner Alergias, Perfil Basal, Borradores, Evoluciones + Adendas y Estudios)",
)
def read_patient_hce(
    patient_id: UUID,
    actor: HCEReadUser,
    db: DbSession,
    incluir_inactivos: Annotated[bool, Query()] = False,
) -> HCECompletaResponse:
    return get_patient_hce(db, patient_id=patient_id, actor=actor, incluir_inactivos=incluir_inactivos)


# --- 2. Perfil Clínico Basal — Escritura y Borrado Lógico (Exclusivo MEDICO) ---


@router.post(
    "/api/v1/clinical/patients/{patient_id}/allergies",
    response_model=AlergiaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar alergia en Perfil Basal (exclusivo MEDICO)",
)
def clinical_create_allergy(
    patient_id: UUID, payload: AlergiaCreate, actor: HCEWriteUser, db: DbSession
) -> AlergiaResponse:
    return create_allergy(db, patient_id=patient_id, payload=payload, actor=actor)


@router.post(
    "/api/v1/clinical/allergies/{alergia_id}/deactivate",
    response_model=AlergiaResponse,
    summary="Desactivar alergia mediante borrado lógico (activo=false, nunca DELETE físico — exclusivo MEDICO)",
)
def clinical_deactivate_allergy(
    alergia_id: UUID, actor: HCEWriteUser, db: DbSession
) -> AlergiaResponse:
    return deactivate_allergy(db, alergia_id=alergia_id, actor=actor)


@router.post(
    "/api/v1/clinical/patients/{patient_id}/antecedents",
    response_model=AntecedenteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar antecedente en Perfil Basal (exclusivo MEDICO)",
)
def clinical_create_antecedent(
    patient_id: UUID, payload: AntecedenteCreate, actor: HCEWriteUser, db: DbSession
) -> AntecedenteResponse:
    return create_antecedent(db, patient_id=patient_id, payload=payload, actor=actor)


@router.post(
    "/api/v1/clinical/antecedents/{antecedente_id}/deactivate",
    response_model=AntecedenteResponse,
    summary="Desactivar antecedente mediante borrado lógico (exclusivo MEDICO)",
)
def clinical_deactivate_antecedent(
    antecedente_id: UUID, actor: HCEWriteUser, db: DbSession
) -> AntecedenteResponse:
    return deactivate_antecedent(db, antecedente_id=antecedente_id, actor=actor)


@router.post(
    "/api/v1/clinical/patients/{patient_id}/medications",
    response_model=MedicacionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar medicación habitual en Perfil Basal (exclusivo MEDICO)",
)
def clinical_create_medication(
    patient_id: UUID, payload: MedicacionCreate, actor: HCEWriteUser, db: DbSession
) -> MedicacionResponse:
    return create_medication(db, patient_id=patient_id, payload=payload, actor=actor)


@router.post(
    "/api/v1/clinical/medications/{medicacion_id}/deactivate",
    response_model=MedicacionResponse,
    summary="Desactivar medicación habitual mediante borrado lógico (exclusivo MEDICO)",
)
def clinical_deactivate_medication(
    medicacion_id: UUID, actor: HCEWriteUser, db: DbSession
) -> MedicacionResponse:
    return deactivate_medication(db, medicacion_id=medicacion_id, actor=actor)


# --- 3. Evoluciones Episódicas, Autoguardado H-01 / RN-08, Cierre Inmutable RN-03 y Adendas ---


@router.post(
    "/api/v1/clinical/patients/{patient_id}/evolutions/draft",
    response_model=EvolucionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear evolución clínica en borrador (BORRADOR_PENDIENTE — exclusivo MEDICO)",
)
def clinical_create_draft(
    patient_id: UUID, payload: EvolucionDraftCreate, actor: HCEWriteUser, db: DbSession
) -> EvolucionResponse:
    return create_evolution_draft(db, patient_id=patient_id, payload=payload, actor=actor)


@router.put(
    "/api/v1/clinical/evolutions/{entrada_id}",
    response_model=EvolucionResponse,
    summary="Actualizar evolución en BORRADOR_PENDIENTE (409 si está CERRADA_INMUTABLE — RN-03)",
)
def clinical_update_draft(
    entrada_id: UUID, payload: EvolucionDraftUpdate, actor: HCEWriteUser, db: DbSession
) -> EvolucionResponse:
    return update_evolution_draft(db, entrada_id=entrada_id, payload=payload, actor=actor)


@router.post(
    "/api/v1/clinical/patients/{patient_id}/evolutions/autosave-timeout",
    response_model=AutosaveTimeoutResponse,
    summary="Autoguardar evolución en BORRADOR_PENDIENTE y cerrar sesión ante timeout de 30 min (H-01 / CA-04)",
)
def clinical_autosave_timeout(
    patient_id: UUID, payload: AutosaveTimeoutRequest, actor: HCEAutosaveTimeoutUser, db: DbSession
) -> AutosaveTimeoutResponse:
    return autosave_evolution_on_timeout(db, patient_id=patient_id, payload=payload, actor=actor)


@router.post(
    "/api/v1/clinical/evolutions/{entrada_id}/close",
    response_model=EvolucionResponse,
    summary="Firmar y cerrar evolución de forma inmutable estampando matrícula (RN-03 — exclusivo MEDICO)",
)
def clinical_close_evolution(
    entrada_id: UUID, actor: HCEWriteUser, db: DbSession
) -> EvolucionResponse:
    return close_evolution_immutable(db, entrada_id=entrada_id, actor=actor)


@router.post(
    "/api/v1/clinical/evolutions/{entrada_id}/addenda",
    response_model=EvolucionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar Adenda vinculada a una evolución cerrada (RN-03 — exclusivo MEDICO)",
)
def clinical_create_addendum(
    entrada_id: UUID, payload: AdendaCreate, actor: HCEWriteUser, db: DbSession
) -> EvolucionResponse:
    return create_evolution_addendum(db, parent_entrada_id=entrada_id, payload=payload, actor=actor)


# --- 4. Documentos Adjuntos Opcionales y Segregados en S3/MinIO (RF-07 / RN-05) ---


@router.post(
    "/api/v1/clinical/patients/{patient_id}/attachments",
    response_model=DocumentoAdjuntoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Subir documento adjunto privado (JPG/PNG/PDF <= 10 MB; CLINICO exclusivo MEDICO — RN-05)",
)
async def clinical_upload_attachment(
    patient_id: UUID,
    actor: OperationalAgendaUser,
    db: DbSession,
    file: Annotated[UploadFile, File(...)],
    categoria: Annotated[CategoriaDocumento, Form()] = "ADMINISTRATIVO",
    id_turno: Annotated[UUID | None, Form()] = None,
) -> DocumentoAdjuntoResponse:
    content = await _read_attachment_bounded(file)
    canal = "MEDICO" if actor.rol == "MEDICO" else "RECEPCION"
    return upload_attachment(
        db,
        patient_id=patient_id,
        turno_id=id_turno,
        categoria=categoria,
        filename=file.filename,
        content_type=file.content_type,
        content=content,
        canal=canal,
        actor=actor,
    )


@router.get(
    "/api/v1/clinical/patients/{patient_id}/attachments",
    response_model=list[DocumentoAdjuntoResponse],
    summary="Listar adjuntos del paciente respetando segregación RN-05 (ADMINISTRATIVO vs CLINICO)",
)
def clinical_list_attachments(
    patient_id: UUID,
    actor: OperationalAgendaUser,
    db: DbSession,
    categoria: Annotated[CategoriaDocumento | None, Query()] = None,
) -> list[DocumentoAdjuntoResponse]:
    return list_patient_attachments(db, patient_id=patient_id, actor=actor, categoria=categoria)


@router.get(
    "/api/v1/clinical/attachments/{document_id}/download-url",
    response_model=SignedDownloadUrlResponse,
    summary="Generar Signed URL temporal de 5 minutos para descarga privada (RN-05)",
)
def clinical_get_signed_url(
    document_id: UUID,
    actor: OperationalAgendaUser,
    db: DbSession,
) -> SignedDownloadUrlResponse:
    return get_attachment_signed_download_url(db, document_id=document_id, actor=actor)


@router.post(
    "/api/v1/public/appointments/{turno_id}/attachments",
    response_model=DocumentoAdjuntoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Carga opcional de adjunto por el paciente durante reserva Web/WhatsApp (RF-07 / RN-05)",
)
async def public_upload_appointment_attachment(
    turno_id: UUID,
    db: DbSession,
    file: Annotated[UploadFile, File(...)],
    dni: Annotated[str, Form(min_length=6, max_length=20)],
    categoria: Annotated[CategoriaDocumento, Form()] = "ADMINISTRATIVO",
    canal: Annotated[str, Form()] = "WEB",
) -> DocumentoAdjuntoResponse:
    content = await _read_attachment_bounded(file)
    return upload_public_appointment_attachment(
        db,
        turno_id=turno_id,
        dni=dni,
        categoria=categoria,
        filename=file.filename,
        content_type=file.content_type,
        content=content,
        canal=canal,
    )
