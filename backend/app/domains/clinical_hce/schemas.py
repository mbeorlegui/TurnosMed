from pydantic import BaseModel


class ClinicalDomainStatusResponse(BaseModel):
    domain: str
    status: str
    phase_ready: str
    responsibilities: list[str]
    trust_boundary: str
