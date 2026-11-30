import os
from unittest.mock import MagicMock, patch

from botocore.exceptions import ClientError, EndpointConnectionError
from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.core.database import check_database_health
from app.core.storage import ensure_private_buckets
from app.main import create_app


def test_app_lifespan_startup_and_root_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify FastAPI boots cleanly through ASGI lifespan startup and shutdown."""
    monkeypatch.setenv("APP_ENV", "test")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        app = create_app()
        with TestClient(app) as client:
            root_resp = client.get("/")
            assert root_resp.status_code == 200
            payload = root_resp.json()
            assert payload["service"] == "TurnosMed"
            assert payload["architecture"] == "Modular Monolith"
            assert payload["health_url"] == "/api/health"
            assert payload["docs_url"] == "/docs"
    finally:
        get_settings.cache_clear()


def test_health_endpoint_reports_overall_status_from_dependencies() -> None:
    """Verify /api/health returns ok when both DB and storage are ok, and degraded otherwise."""
    app = create_app()
    client = TestClient(app)

    with (
        patch("app.main.check_database_health", return_value={"status": "ok", "latency_ms": 1.2}),
        patch(
            "app.main.check_storage_health",
            return_value={
                "status": "ok",
                "latency_ms": 2.4,
                "buckets": {"attachments": "ok", "backups": "ok"},
            },
        ),
    ):
        ok_resp = client.get("/api/health")
        assert ok_resp.status_code == 200
        ok_body = ok_resp.json()
        assert ok_body["status"] == "ok"
        assert ok_body["dependencies"]["postgresql"]["status"] == "ok"
        assert ok_body["dependencies"]["object_storage"]["status"] == "ok"
        assert set(ok_body["domains"]) == {
            "security_admin",
            "scheduling_whatsapp",
            "clinical_hce",
        }

    with (
        patch("app.main.check_database_health", return_value={"status": "unavailable", "latency_ms": 5.0}),
        patch("app.main.check_storage_health", return_value={"status": "ok", "latency_ms": 1.5}),
    ):
        deg_resp = client.get("/api/health")
        assert deg_resp.status_code == 200
        assert deg_resp.json()["status"] == "degraded"


def test_ensure_private_buckets_retries_until_storage_ready() -> None:
    """Verify cold-boot resilience when MinIO takes a moment to accept connections."""
    cfg = Settings(
        s3_bucket_attachments="turnosmed-attachments",
        s3_bucket_backups="turnosmed-backups",
    )
    mock_client = MagicMock()
    mock_client.head_bucket.side_effect = [
        ClientError({"Error": {"Code": "404", "Message": "Not Found"}}, "HeadBucket"),
        {},
    ]

    call_count = 0

    def fake_factory(*_args: object, **_kwargs: object) -> MagicMock:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise EndpointConnectionError(endpoint_url="http://minio:9000")
        return mock_client

    with patch("app.core.storage.create_s3_client", side_effect=fake_factory):
        result = ensure_private_buckets(cfg, max_attempts=3, retry_delay_seconds=0.0)

    assert call_count == 2
    assert result == {
        "turnosmed-attachments": "created",
        "turnosmed-backups": "exists",
    }


@pytest.mark.skipif(
    os.getenv("CI_VERIFY_POSTGRES") != "true",
    reason="Live PostgreSQL check runs when CI_VERIFY_POSTGRES=true",
)
def test_live_postgresql_connectivity_in_ci() -> None:
    """Verify live SQLAlchemy connection against PostgreSQL service container in CI."""
    db_health = check_database_health()
    assert db_health["status"] == "ok", f"PostgreSQL unreachable in CI: {db_health}"
