from datetime import date, datetime
import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.domains.security_admin.crypto import ARGENTINA_TZ

TipoAlergia = Literal["MEDICAMENTO", "ALIMENTO", "AMBIENTAL", "OTRO"]
SeveridadAlergia = Literal["LEVE", "MODERADA", "GRAVE_ANAFILAXIA"]
CategoriaAntecedente = Literal["MEDICO", "QUIRURGICO", "FAMILIAR", "TOXICOLOGICO"]
EstadoEntradaHCE = Literal["BORRADOR_PENDIENTE", "CERRADA_INMUTABLE"]
CategoriaDocumento = Literal["ADMINISTRATIVO", "CLINICO"]
CanalAdjunto = Literal["RECEPCION", "WEB", "WHATSAPP", "MEDICO"]


class ClinicalDomainStatusResponse(BaseModel):
    domain: str
    status: str
    phase_ready: str
    responsibilities: list[str]
    trust_boundary: str


# --- Perfil Clínico Basal (Borrado Lógico Obligatorio) ---


class AlergiaCreate(BaseModel):
    alergeno: str = Field(..., min_length=2, max_length=200)
    tipo_alergia: TipoAlergia
    severidad: SeveridadAlergia
    reaccion_observada: str | None = Field(default=None, max_length=1000)


class AlergiaResponse(BaseModel):
    id_alergia: UUID
    id_paciente: UUID
    alergeno: str
    tipo_alergia: TipoAlergia
    severidad: SeveridadAlergia
    reaccion_observada: str | None = None
    fecha_registro: datetime
    id_profesional_registra: UUID
    profesional_registra_nombre: str | None = None
    activo: bool
    id_profesional_desactiva: UUID | None = None
    fecha_desactivacion: datetime | None = None
    updated_at: datetime


class AntecedenteCreate(BaseModel):
    categoria: CategoriaAntecedente
    descripcion: str = Field(..., min_length=2, max_length=2000)
    fecha_aproximada: str | None = Field(default=None, max_length=50)
    observaciones: str | None = Field(default=None, max_length=1000)

    @field_validator("fecha_aproximada")
    @classmethod
    def validate_fecha_aproximada(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if not trimmed:
            return None

        today_ar = datetime.now(ARGENTINA_TZ).date()

        if re.fullmatch(r"\d{4}", trimmed):
            year = int(trimmed)
            if year < 1900 or year > today_ar.year:
                raise ValueError(f"El año debe estar entre 1900 y {today_ar.year}.")
            return trimmed

        m_my = re.fullmatch(r"(\d{1,2})/(\d{4})", trimmed)
        if m_my:
            month, year = int(m_my.group(1)), int(m_my.group(2))
            if month < 1 or month > 12 or year < 1900 or (year, month) > (today_ar.year, today_ar.month):
                raise ValueError("La fecha aproximada (MM/YYYY) es inválida o futura.")
            return f"{month:02d}/{year}"

        m_ym = re.fullmatch(r"(\d{4})-(\d{1,2})", trimmed)
        if m_ym:
            year, month = int(m_ym.group(1)), int(m_ym.group(2))
            if month < 1 or month > 12 or year < 1900 or (year, month) > (today_ar.year, today_ar.month):
                raise ValueError("La fecha aproximada (YYYY-MM) es inválida o futura.")
            return f"{year}-{month:02d}"

        m_dmy = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", trimmed)
        if m_dmy:
            day, month, year = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
            try:
                parsed = date(year, month, day)
            except ValueError as exc:
                raise ValueError("La fecha aproximada ingresada no existe en el calendario.") from exc
            if year < 1900 or parsed > today_ar:
                raise ValueError("La fecha aproximada no puede ser anterior a 1900 ni futura.")
            return parsed.strftime("%d/%m/%Y")

        m_iso = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", trimmed)
        if m_iso:
            year, month, day = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
            try:
                parsed = date(year, month, day)
            except ValueError as exc:
                raise ValueError("La fecha aproximada ingresada no existe en el calendario.") from exc
            if year < 1900 or parsed > today_ar:
                raise ValueError("La fecha aproximada no puede ser anterior a 1900 ni futura.")
            return parsed.isoformat()

        raise ValueError("Formato de fecha aproximada inválido. Usá YYYY, MM/YYYY o DD/MM/YYYY (sin fechas futuras).")


class AntecedenteResponse(BaseModel):
    id_antecedente: UUID
    id_paciente: UUID
    categoria: CategoriaAntecedente
    descripcion: str
    fecha_aproximada: str | None = None
    observaciones: str | None = None
    fecha_registro: datetime
    id_profesional_registra: UUID
    profesional_registra_nombre: str | None = None
    activo: bool
    id_profesional_desactiva: UUID | None = None
    fecha_desactivacion: datetime | None = None
    updated_at: datetime


class MedicacionCreate(BaseModel):
    principio_activo_o_nombre: str = Field(..., min_length=2, max_length=200)
    dosis_frecuencia: str = Field(..., min_length=2, max_length=200)
    fecha_inicio: date | None = None


class MedicacionResponse(BaseModel):
    id_medicacion: UUID
    id_paciente: UUID
    principio_activo_o_nombre: str
    dosis_frecuencia: str
    fecha_inicio: date | None = None
    fecha_registro: datetime
    id_profesional_registra: UUID
    profesional_registra_nombre: str | None = None
    activo: bool
    id_profesional_desactiva: UUID | None = None
    fecha_desactivacion: datetime | None = None
    updated_at: datetime


# --- Evoluciones Episódicas, Borradores H-01 y Adendas RN-03 ---


class EvolucionDraftCreate(BaseModel):
    id_turno: UUID | None = None
    motivo_consulta: str = Field(..., min_length=2, max_length=500)
    evolucion_texto: str = Field(..., min_length=1, max_length=20000)


class EvolucionDraftUpdate(BaseModel):
    motivo_consulta: str | None = Field(default=None, min_length=2, max_length=500)
    evolucion_texto: str | None = Field(default=None, min_length=1, max_length=20000)


class AutosaveTimeoutRequest(BaseModel):
    id_entrada: UUID | None = None
    id_turno: UUID | None = None
    motivo_consulta: str = Field(default="Evolución en curso (autoguardado por timeout)", min_length=1, max_length=500)
    evolucion_texto: str = Field(..., min_length=1, max_length=20000)
    cerrar_sesion: bool = True


class AdendaCreate(BaseModel):
    motivo_consulta: str = Field(default="Adenda aclaratoria", min_length=2, max_length=500)
    evolucion_texto: str = Field(..., min_length=2, max_length=10000)


class EvolucionResponse(BaseModel):
    id_entrada: UUID
    id_paciente: UUID
    id_profesional: UUID
    profesional_nombre: str | None = None
    id_turno: UUID | None = None
    estado_entrada: EstadoEntradaHCE
    motivo_consulta: str
    evolucion_texto: str
    matricula_profesional_firma: str | None = None
    id_entrada_padre: UUID | None = None
    fecha_hora_registro: datetime
    updated_at: datetime
    adendas: list["EvolucionResponse"] = Field(default_factory=list)


class AutosaveTimeoutResponse(BaseModel):
    entrada: EvolucionResponse
    sesion_cerrada: bool
    detail: str


# --- Documentos Adjuntos (RF-07 / RN-05) ---


class DocumentoAdjuntoResponse(BaseModel):
    id_documento: UUID
    id_paciente: UUID
    id_turno: UUID | None = None
    categoria: CategoriaDocumento
    nombre_archivo_original: str
    mime_type: str
    tamano_bytes: int
    subido_por_canal: CanalAdjunto
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SignedDownloadUrlResponse(BaseModel):
    id_documento: UUID
    categoria: CategoriaDocumento
    nombre_archivo_original: str
    mime_type: str
    signed_url: str
    expires_in_seconds: int


# --- Vista Unificada de HCE ---


class PacienteResumenHCE(BaseModel):
    id_paciente: UUID
    dni: str
    nombre_completo: str
    obra_social_prepaga: str | None = None
    nro_afiliado: str | None = None


class HCECompletaResponse(BaseModel):
    solo_lectura: bool
    paciente: PacienteResumenHCE
    tiene_alergia_grave: bool
    banner_alergias: list[AlergiaResponse]
    alergias: list[AlergiaResponse]
    antecedentes: list[AntecedenteResponse]
    medicacion_habitual: list[MedicacionResponse]
    borradores_pendientes: list[EvolucionResponse]
    evoluciones: list[EvolucionResponse]
    adjuntos_clinicos: list[DocumentoAdjuntoResponse]
