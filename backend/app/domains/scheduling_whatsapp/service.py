"""Business services for `scheduling_whatsapp` (implemented in Phase 4 and Phase 5)."""

from app.domains.scheduling_whatsapp.schemas import SchedulingDomainStatusResponse


def get_domain_status() -> SchedulingDomainStatusResponse:
    return SchedulingDomainStatusResponse(
        domain="scheduling_whatsapp",
        status="initialized",
        phase_ready="Fase 1 (Estructura Base) — lógica en Fase 4 y Fase 5",
        responsibilities=[
            "Agendas multiprofesionales, especialidades y bloqueos (RF-01)",
            "Reserva multicanal con bloqueo atómico TTL 5m (RN-02 / CA-01) y sobreturnos exclusivos (RN-01)",
            "Sala de Espera en vivo (RF-05) y Cancelar Jornada por Imprevisto (H-03)",
            "Orquestador Híbrido WhatsApp (Reglas vs. LLM Groq/Ollama con guardarraíl RN-04, RN-06 y Handoff)",
        ],
        trust_boundary="Aislado al 100% de clinical_hce; el LLM solo consulta grilla horaria anónima (RN-04).",
    )
