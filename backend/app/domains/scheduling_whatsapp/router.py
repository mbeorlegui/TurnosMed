from fastapi import APIRouter

from app.domains.scheduling_whatsapp.schemas import SchedulingDomainStatusResponse
from app.domains.scheduling_whatsapp.service import get_domain_status

router = APIRouter(
    prefix="/api/v1/scheduling",
    tags=["Dominio 2 · Turnos y WhatsApp (scheduling_whatsapp)"],
)


@router.get(
    "/status",
    response_model=SchedulingDomainStatusResponse,
    summary="Estado estructural del dominio scheduling_whatsapp",
)
def scheduling_domain_status() -> SchedulingDomainStatusResponse:
    """Confirma el montaje modular y los límites de confianza del dominio `scheduling_whatsapp`."""
    return get_domain_status()
