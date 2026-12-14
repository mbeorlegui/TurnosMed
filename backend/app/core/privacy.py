"""Privacy & Ley 25.326 helpers: PII/clinical isolation for Admin audit and external LLM calls."""

from typing import Any

from app.core.logging import sanitize_path_for_telemetry, sanitize_payload

ALLOWED_EXTERNAL_SLOT_FIELDS: frozenset[str] = frozenset(
    {"id_profesional", "profesional_nombre", "especialidad", "fecha_hora_inicio", "duracion_minutos"}
)


def sanitize_audit_metadata_for_admin(metadata: dict[str, Any] | None) -> dict[str, Any]:
    """Strip any patient identifiers or clinical text before exposing audit entries to ADMIN (CA-03 / Ley 25.326)."""
    if not metadata:
        return {}
    cleaned = sanitize_payload(metadata)
    if not isinstance(cleaned, dict):
        return {}
    # Remove any explicit patient ID references so ADMIN cannot correlate patients across events.
    cleaned.pop("id_paciente", None)
    cleaned.pop("paciente_id", None)
    if isinstance(cleaned.get("path"), str):
        cleaned["path"] = sanitize_path_for_telemetry(cleaned["path"])
    return cleaned


def anonymize_slots_for_external_llm(slots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Project availability slots strictly to anonymous scheduling fields before calling external LLM (RN-04)."""
    return [
        {k: v for k, v in slot.items() if k in ALLOWED_EXTERNAL_SLOT_FIELDS}
        for slot in slots
    ]
