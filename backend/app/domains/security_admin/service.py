"""Business services for `security_admin` (implemented in Phase 3 and Phase 7)."""

from app.domains.security_admin.schemas import DomainStatusResponse


def get_domain_status() -> DomainStatusResponse:
    return DomainStatusResponse(
        domain="security_admin",
        status="initialized",
        phase_ready="Fase 1 (Estructura Base) — lógica en Fase 3 y Fase 7",
        responsibilities=[
            "Autenticación, 2FA TOTP diario y timeout 30m (RF-08)",
            "Validación de matrícula médica obligatoria (RN-07)",
            "Middleware RBAC + ABAC y segregación estricta de ADMIN (CA-03)",
            "Parámetros del consultorio, auditoría técnica sin PII y backups cifrados .tmbak (H-02/H-04)",
        ],
        trust_boundary="Sin acceso a datos filiatorios de pacientes, agenda operativa ni HCE.",
    )
