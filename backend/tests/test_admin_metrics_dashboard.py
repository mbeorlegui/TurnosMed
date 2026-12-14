import os

from fastapi.testclient import TestClient
import pytest

from app.core.database import SessionLocal, engine
from app.core.rate_limit import rate_limiter
from app.core.seed import DEFAULT_SEED_PASSWORD, seed_database
from app.core.telemetry import TelemetryStore, collect_server_metrics, telemetry_store
from app.domains.security_admin.crypto import decrypt_totp_secret, get_current_totp_code
from app.domains.security_admin.models import AuditoriaAccesoHCE, UsuarioInterno
from app.main import create_app


def _pg_tests_enabled() -> bool:
    return os.getenv("CI_VERIFY_POSTGRES") == "true" or os.getenv("RUN_PG_TESTS") == "true"


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> None:
    rate_limiter.reset()


def test_telemetry_store_tracks_tokens_models_endpoints_and_rpm() -> None:
    store = TelemetryStore()
    store.record_http_request(
        request_id="req-1",
        method="GET",
        path="/api/health",
        status_code=200,
        latency_ms=12.4,
    )
    store.record_http_request(
        request_id="req-2",
        method="POST",
        path="/api/v1/whatsapp/webhook",
        status_code=429,
        latency_ms=3.2,
    )
    store.record_llm_call(
        {
            "provider": "groq",
            "model": "llama-3.1-8b-instant",
            "prompt_tokens": 120,
            "completion_tokens": 45,
            "latency_ms": 240.5,
            "status": "ok",
            "guardrail_triggered": False,
            "fallback_triggered": False,
        },
        request_id="req-llm-1",
    )
    store.record_llm_call(
        {
            "provider": "groq",
            "model": "llama-3.1-8b-instant",
            "prompt_tokens": 80,
            "completion_tokens": 0,
            "latency_ms": 50.0,
            "status": "guardrail",
            "guardrail_triggered": True,
            "fallback_triggered": True,
        },
        request_id="req-llm-2",
    )

    snap = store.snapshot_metrics()
    assert snap["http"]["total_requests"] == 2
    assert snap["http"]["error_requests"] == 1
    assert snap["http"]["rate_limited_requests"] == 1
    assert snap["http"]["requests_per_minute"] == 2
    assert len(snap["http"]["top_endpoints"]) == 2

    llm = snap["llm"]
    assert llm["total_calls"] == 2
    assert llm["prompt_tokens"] == 200
    assert llm["completion_tokens"] == 45
    assert llm["total_tokens"] == 245
    assert llm["avg_tokens_per_call"] == 122.5
    assert llm["guardrail_blocks"] == 1
    assert llm["fallback_triggers"] == 1
    assert llm["by_provider"]["groq"] == 2
    assert llm["by_model"]["llama-3.1-8b-instant"]["total_tokens"] == 245
    assert len(llm["recent_calls"]) == 2


def test_collect_server_metrics_returns_structured_host_info() -> None:
    server = collect_server_metrics(engine)
    assert isinstance(server["hostname"], str) and len(server["hostname"]) > 0
    assert server["cpu_count"] >= 1
    assert server["active_threads"] >= 1
    assert "memory" in server
    assert "disk" in server
    assert "db_pool" in server


def _login_headers(client: TestClient, email: str) -> dict[str, str]:
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": DEFAULT_SEED_PASSWORD},
    )
    assert login_resp.status_code == 200
    body = login_resp.json()
    if body["status"] == "AUTHENTICATED":
        return {"Authorization": f"Bearer {body['access_token']}"}
    assert body["status"] == "2FA_REQUIRED"
    with SessionLocal() as db:
        user = db.query(UsuarioInterno).filter_by(email=email).first()
        assert user is not None and user.secret_2fa is not None
        code = get_current_totp_code(decrypt_totp_secret(user.secret_2fa))
    verify_resp = client.post(
        "/api/v1/auth/2fa/verify",
        json={"challenge_token": body["challenge_token"], "code": code},
    )
    assert verify_resp.status_code == 200
    return {"Authorization": f"Bearer {verify_resp.json()['access_token']}"}


@pytest.mark.skipif(not _pg_tests_enabled(), reason="PostgreSQL integration test disabled")
def test_admin_metrics_dashboard_endpoints_and_rbac() -> None:
    with SessionLocal() as db:
        seed_database(db)
    app = create_app()
    client = TestClient(app)

    admin_hdr = _login_headers(client, "admin@turnosmed.local")
    medico_hdr = _login_headers(client, "dr.gomez@turnosmed.local")
    recep_hdr = _login_headers(client, "recepcion@turnosmed.local")

    # Non-admin roles must be blocked with 403
    for hdr in (medico_hdr, recep_hdr):
        assert client.get("/api/v1/admin/telemetry", headers=hdr).status_code == 403
        assert client.post("/api/v1/admin/telemetry/reset", headers=hdr).status_code == 403

    # Record sample LLM usage and verify full dashboard payload for ADMIN
    telemetry_store.record_llm_call(
        {
            "provider": "groq",
            "model": "llama-3.1-8b-instant",
            "prompt_tokens": 150,
            "completion_tokens": 50,
            "latency_ms": 180.0,
            "status": "ok",
            "guardrail_triggered": False,
            "fallback_triggered": False,
        },
        request_id="req-dashboard-test",
    )

    resp = client.get("/api/v1/admin/telemetry?limit=25", headers=admin_hdr)
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["metrics"]["llm"]["total_tokens"] >= 200
    assert "server" in payload and "cpu_count" in payload["server"]
    assert "dependencies" in payload and "postgresql" in payload["dependencies"]
    assert "runtime" in payload and "llm_provider" in payload["runtime"]

    # Reset telemetry counters and verify audit log entry
    reset_resp = client.post("/api/v1/admin/telemetry/reset", headers=admin_hdr)
    assert reset_resp.status_code == 200
    assert "reset_at" in reset_resp.json()

    after_reset = client.get("/api/v1/admin/telemetry", headers=admin_hdr)
    assert after_reset.status_code == 200
    assert after_reset.json()["metrics"]["llm"]["total_tokens"] == 0

    with SessionLocal() as db:
        assert db.query(AuditoriaAccesoHCE).filter_by(accion="ADMIN_TELEMETRY_RESET").count() >= 1
