"""Business services for `clinical_hce` (implemented in Phase 6)."""

from app.domains.clinical_hce.schemas import ClinicalDomainStatusResponse


def get_domain_status() -> ClinicalDomainStatusResponse:
    return ClinicalDomainStatusResponse(
        domain="clinical_hce",
        status="initialized",
        phase_ready="Fase 1 (Estructura Base) — lógica en Fase 6",
        responsibilities=[
            "Perfil Clínico Basal estructurado (Alergias, Antecedentes, Medicación) con borrado lógico",
            "Evoluciones episódicas inmutables (RN-03) + Adendas vinculadas y matrícula estampada",
            "Autoguardado en BORRADOR_PENDIENTE ante timeout 30m (H-01 / RN-08 / CA-04)",
            "Adjuntos privados en S3/MinIO (JPG/PNG/PDF <= 10 MB) con Signed URLs 5m y segregación RN-05",
        ],
        trust_boundary="Dominio HCE protegido (Leyes 25.326/26.529): bloqueado 403 para ADMIN, bot/LLM y Recepción sin ABAC.",
    )
