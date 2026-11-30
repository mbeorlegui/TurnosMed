from fastapi import APIRouter

from app.domains.security_admin.schemas import DomainStatusResponse
from app.domains.security_admin.service import get_domain_status

router = APIRouter(
    prefix="/api/v1/security",
    tags=["Dominio 1 · Seguridad y Admin (security_admin)"],
)


@router.get(
    "/status",
    response_model=DomainStatusResponse,
    summary="Estado estructural del dominio security_admin",
)
def security_domain_status() -> DomainStatusResponse:
    """Confirma el montaje modular y los límites de confianza del dominio `security_admin`."""
    return get_domain_status()
