from fastapi import APIRouter

from app.domains.clinical_hce.schemas import ClinicalDomainStatusResponse
from app.domains.clinical_hce.service import get_domain_status

router = APIRouter(
    prefix="/api/v1/clinical",
    tags=["Dominio 3 · Historia Clínica Electrónica (clinical_hce)"],
)


@router.get(
    "/status",
    response_model=ClinicalDomainStatusResponse,
    summary="Estado estructural del dominio clinical_hce",
)
def clinical_domain_status() -> ClinicalDomainStatusResponse:
    """Confirma el montaje modular y los límites de confianza del dominio protegido `clinical_hce`."""
    return get_domain_status()
