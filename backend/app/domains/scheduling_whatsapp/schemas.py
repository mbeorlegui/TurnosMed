from pydantic import BaseModel


class SchedulingDomainStatusResponse(BaseModel):
    domain: str
    status: str
    phase_ready: str
    responsibilities: list[str]
    trust_boundary: str
