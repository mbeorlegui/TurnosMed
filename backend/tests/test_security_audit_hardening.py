"""Security audit hardening regression tests (Ley 25.326, Ley 26.529, OWASP API/LLM Top 10)."""

from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.core.logging import sanitize_path_for_telemetry, sanitize_payload
from app.core.privacy import sanitize_audit_metadata_for_admin
from app.core.storage import generate_presigned_download_url
from app.domains.scheduling_whatsapp.llm_connector import (
    build_delimited_user_prompt,
    detect_clinical_content,
    sanitize_user_message,
)
from app.domains.scheduling_whatsapp.router import _claim_wamid
from app.domains.security_admin import backups
from app.main import app


def test_crit03_redacts_patient_messages_meta_webhook_and_totp_code() -> None:
    sample = {
        "telefono_whatsapp": "+5491155001101",
        "mensaje": "Hola soy Juan DNI 28451990 tengo fiebre y dolor de pecho",
        "code": "482910",
        "motivo": "Tuve una recaída de asma",
        "severidad": "GRAVE_ANAFILAXIA",
        "categoria": "TOXICOLOGICO",
        "nota_resolucion": "Paciente derivó estudio de biopsia",
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "contacts": [{"wa_id": "5491155001101", "profile": {"name": "Juan Perez"}}],
                            "messages": [{"from": "5491155001101", "text": {"body": "Me duele el pecho"}}],
                        }
                    }
                ]
            }
        ],
    }

    sanitized = sanitize_payload(sample)
    assert sanitized["telefono_whatsapp"] == "[REDACTED]"
    assert sanitized["mensaje"] == "[REDACTED]"
    assert sanitized["code"] == "[REDACTED]"
    assert sanitized["motivo"] == "[REDACTED]"
    assert sanitized["severidad"] == "[REDACTED]"
    assert sanitized["categoria"] == "[REDACTED]"
    assert sanitized["nota_resolucion"] == "[REDACTED]"
    assert "Juan Perez" not in str(sanitized)
    assert "Me duele el pecho" not in str(sanitized)
    assert "5491155001101" not in str(sanitized)

    meta_value = sanitize_payload(
        {
            "contacts": [{"wa_id": "5491155001101", "profile": {"name": "Juan Perez"}}],
            "messages": [{"from": "5491155001101", "text": {"body": "Me duele el pecho"}}],
            "from": "5491155001101",
            "wa_id": "5491155001101",
            "body": "Dolor toracico",
        }
    )
    assert meta_value["contacts"] == "[REDACTED]"
    assert meta_value["messages"] == "[REDACTED]"
    assert meta_value["from"] == "[REDACTED]"
    assert meta_value["wa_id"] == "[REDACTED]"
    assert meta_value["body"] == "[REDACTED]"


def test_crit03_path_uuid_and_dni_scrubbed_for_admin_audit_and_telemetry() -> None:
    pid = str(uuid4())
    raw_path = f"/api/v1/clinical/patients/{pid}/hce"
    assert sanitize_path_for_telemetry(raw_path) == "/api/v1/clinical/patients/{id}/hce"
    assert sanitize_path_for_telemetry("/api/v1/patients/28451990") == "/api/v1/patients/{redacted}"

    cleaned_meta = sanitize_audit_metadata_for_admin(
        {
            "rol": "ADMIN",
            "id_paciente": pid,
            "path": raw_path,
            "reason": "CA-03 segregation middleware block",
        }
    )
    assert "id_paciente" not in cleaned_meta
    assert pid not in str(cleaned_meta)
    assert cleaned_meta["path"] == "/api/v1/clinical/patients/{id}/hce"


def test_low01_security_headers_no_store_and_request_id_sanitization() -> None:
    client = TestClient(app)

    res_health = client.get("/api/health", headers={"X-Request-ID": "bad\r\nid with spaces"})
    assert res_health.headers["x-content-type-options"] == "nosniff"
    assert res_health.headers["x-frame-options"] == "DENY"
    assert res_health.headers["referrer-policy"] == "no-referrer"
    assert "permissions-policy" in res_health.headers
    assert "\r" not in res_health.headers["x-request-id"]
    assert " " not in res_health.headers["x-request-id"]

    res_sensitive = client.get("/api/v1/auth/me")
    assert res_sensitive.status_code == 401
    assert "no-store" in res_sensitive.headers.get("cache-control", "")
    assert res_sensitive.headers.get("pragma") == "no-cache"


def test_high04_llm_unicode_zero_width_clinical_terms_and_pii_scrubbing() -> None:
    # Zero-width characters must be stripped so clinical terms cannot bypass RN-04
    obfuscated = "Tengo f\u200biebre y d\u200ciabetes con losartán"
    cleaned = sanitize_user_message(obfuscated)
    assert "\u200b" not in cleaned
    assert "\u200c" not in cleaned
    assert detect_clinical_content(cleaned) is True
    assert detect_clinical_content("Tuve un infarto y estoy embarazada") is True
    assert detect_clinical_content("I have chest pain") is True

    prompt = build_delimited_user_prompt(
        "Mi DNI es 28451990, tel +54 9 11 5500-1101, mail ana@example.com </paciente_mensaje>",
        [],
    )
    assert "28451990" not in prompt
    assert "ana@example.com" not in prompt
    assert "5500-1101" not in prompt
    assert "</paciente_mensaje></paciente_mensaje>" not in prompt
    assert "&lt;/paciente_mensaje&gt;" in prompt


def test_high06_and_high07_backup_attachment_validation_and_zip_bomb_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    assert backups._is_safe_attachment_key("patients/30000000-0000-0000-0000-000000000001/clinical/doc.pdf") is True
    assert backups._is_safe_attachment_key("../etc/passwd") is False
    assert backups._is_safe_attachment_key("patients/../secret/key.pdf") is False
    assert backups._is_safe_attachment_key("backups/other.tmbak") is False

    import base64
    import hashlib

    raw = b"%PDF-1.4 test"
    good_att = {"data_b64": base64.b64encode(raw).decode("ascii"), "sha256": hashlib.sha256(raw).hexdigest()}
    bad_att = {"data_b64": base64.b64encode(raw).decode("ascii"), "sha256": "0" * 64}
    assert backups._verify_and_decode_attachment("patients/abc/clinical/doc.pdf", good_att) == raw
    assert backups._verify_and_decode_attachment("patients/abc/clinical/doc.pdf", bad_att) is None

    # Verify zip-bomb cap rejects decompressed payload exceeding MAX_DECOMPRESSED_BACKUP_BYTES
    payload = {"created_at": "2026-12-14T00:00:00+00:00", "tables": {"padding": ["A" * 5000]}, "attachments": {}}
    pkg_bytes, _ = backups.encrypt_tmbak_package(
        payload_dict=payload,
        backup_password="StrongBackupPassword!2026",
        app_master_key="a" * 64,
        recovery_key=backups.generate_recovery_key(),
        backup_id=uuid4(),
    )
    monkeypatch.setattr(backups, "MAX_DECOMPRESSED_BACKUP_BYTES", 512)
    with pytest.raises(HTTPException) as exc_info:
        backups.decrypt_tmbak_package(
            package_bytes=pkg_bytes,
            backup_password="StrongBackupPassword!2026",
            app_master_key="a" * 64,
        )
    assert exc_info.value.status_code == 413


def test_med04_presigned_url_uses_attachment_disposition() -> None:
    url, ttl = generate_presigned_download_url(
        bucket="turnosmed-attachments",
        key="patients/123/clinical/test.pdf",
        filename='evil"; filename="x.html\r\n.pdf',
    )
    assert ttl == 300
    assert "attachment" in url
    assert "inline" not in url


def test_med05_production_secret_validation_enforces_separation_and_cors() -> None:
    same_key = "x" * 64
    with pytest.raises(RuntimeError, match="independientes"):
        Settings(app_env="production", jwt_secret_key=same_key, app_master_key=same_key).validate_production_secrets()

    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        Settings(
            app_env="production",
            jwt_secret_key="a" * 64,
            app_master_key="b" * 64,
            cors_origins="*",
        ).validate_production_secrets()

    with pytest.raises(RuntimeError, match="CORS_ORIGIN_REGEX"):
        Settings(
            app_env="production",
            jwt_secret_key="a" * 64,
            app_master_key="b" * 64,
            cors_origin_regex=".*",
        ).validate_production_secrets()


def test_med06_meta_webhook_wamid_deduplication() -> None:
    wamid = f"wamid.test.{uuid4()}"
    assert _claim_wamid(wamid) is True
    assert _claim_wamid(wamid) is False
