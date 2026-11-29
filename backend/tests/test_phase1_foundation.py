import ast
import json
import logging
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import REDACTED_VALUE, StructuredJsonFormatter, log_llm_usage, sanitize_payload
from app.core.telemetry import telemetry_store
from app.main import create_app


def test_database_url_normalizes_for_psycopg3() -> None:
    cfg_pg = Settings(database_url="postgresql://user:pass@db.supabase.co:5432/postgres")
    assert cfg_pg.database_url.startswith("postgresql+psycopg://")

    cfg_legacy = Settings(database_url="postgres://user:pass@db.supabase.co:5432/postgres")
    assert cfg_legacy.database_url.startswith("postgresql+psycopg://")


def test_metrics_endpoint_returns_http_and_llm_telemetry() -> None:
    telemetry_store.reset()
    app = create_app()
    client = TestClient(app)

    client.get("/api/v1/security/status")
    resp = client.get("/api/metrics")
    assert resp.status_code == 200
    body = resp.json()
    assert body["service"] == "TurnosMed"
    assert body["http"]["total_requests"] >= 1
    assert "latency" in body["http"]
    assert "total_tokens" in body["llm"]


def test_openapi_swagger_and_domain_routes_registered() -> None:
    app = create_app()
    client = TestClient(app)

    docs_resp = client.get("/docs")
    assert docs_resp.status_code == 200
    assert "TurnosMed API" in docs_resp.text

    openapi_resp = client.get("/openapi.json")
    assert openapi_resp.status_code == 200
    schema = openapi_resp.json()
    assert schema["info"]["title"] == "TurnosMed API"
    assert "/api/health" in schema["paths"]
    assert "/api/metrics" in schema["paths"]
    assert "/api/v1/security/status" in schema["paths"]
    assert "/api/v1/scheduling/status" in schema["paths"]
    assert "/api/v1/clinical/status" in schema["paths"]
    assert "BearerAuth" in schema["components"]["securitySchemes"]


def test_domain_status_endpoints_and_response_headers() -> None:
    app = create_app()
    client = TestClient(app)

    for path, expected_domain in (
        ("/api/v1/security/status", "security_admin"),
        ("/api/v1/scheduling/status", "scheduling_whatsapp"),
        ("/api/v1/clinical/status", "clinical_hce"),
    ):
        resp = client.get(path)
        assert resp.status_code == 200
        assert resp.json()["domain"] == expected_domain
        assert "x-request-id" in resp.headers
        assert "x-response-time-ms" in resp.headers


def test_sanitize_payload_redacts_secrets_pii_and_clinical_data() -> None:
    raw = {
        "action": "reserve_slot",
        "dni": "30123456",
        "nombre_completo": "Juan Perez",
        "password": "SuperSecretPassword123!",
        "api_key": "gsk_live_secret",
        "nested": {
            "evolucion_texto": "Paciente presenta cefalea severa",
            "alergeno": "Penicilina",
            "canal_origen": "WEB",
        },
    }
    clean = sanitize_payload(raw)

    assert clean["action"] == "reserve_slot"
    assert clean["nested"]["canal_origen"] == "WEB"
    assert clean["dni"] == REDACTED_VALUE
    assert clean["nombre_completo"] == REDACTED_VALUE
    assert clean["password"] == REDACTED_VALUE
    assert clean["api_key"] == REDACTED_VALUE
    assert clean["nested"]["evolucion_texto"] == REDACTED_VALUE
    assert clean["nested"]["alergeno"] == REDACTED_VALUE


def test_structured_json_formatter_and_llm_telemetry() -> None:
    telemetry_store.reset()
    formatter = StructuredJsonFormatter(service="turnosmed-backend", environment="test")
    record = logging.LogRecord(
        name="turnosmed.http",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="HTTP request completed",
        args=(),
        exc_info=None,
    )
    record.event = "http.request"
    record.http = {"method": "POST", "path": "/api/test", "status_code": 200, "latency_ms": 12.34}
    record.payload = {"password": "secret", "canal_origen": "WHATSAPP"}

    rendered = json.loads(formatter.format(record))
    assert rendered["event"] == "http.request"
    assert rendered["http"]["status_code"] == 200
    assert rendered["http"]["latency_ms"] == 12.34
    assert rendered["payload"]["password"] == REDACTED_VALUE
    assert rendered["payload"]["canal_origen"] == "WHATSAPP"

    log_llm_usage(
        provider="groq",
        model="llama-3.3-70b-versatile",
        prompt_tokens=120,
        completion_tokens=45,
        latency_ms=215.5,
        status="ok",
    )
    metrics = telemetry_store.snapshot_metrics()
    assert metrics["llm"]["total_calls"] == 1
    assert metrics["llm"]["prompt_tokens"] == 120
    assert metrics["llm"]["completion_tokens"] == 45
    assert metrics["llm"]["total_tokens"] == 165
    assert metrics["llm"]["by_provider"]["groq"] == 1


def test_rn04_scheduling_domain_never_imports_clinical_hce() -> None:
    """Architectural fitness test enforcing RN-04 isolation at module boundary."""
    scheduling_dir = Path(__file__).resolve().parents[1] / "app" / "domains" / "scheduling_whatsapp"
    for py_file in scheduling_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert "clinical_hce" not in alias.name, f"RN-04 violation in {py_file}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert "clinical_hce" not in node.module, f"RN-04 violation in {py_file}"
