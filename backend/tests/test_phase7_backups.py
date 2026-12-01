from datetime import datetime, timedelta, timezone
import os
from typing import Any
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import delete, select, text
from sqlalchemy.exc import DBAPIError

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.rate_limit import rate_limiter
from app.core.seed import (
    DEFAULT_SEED_PASSWORD,
    MEDICO_GOMEZ_ID,
    seed_database,
)
from app.domains.clinical_hce.models import DocumentoAdjunto, HistoriaClinicaEntrada
from app.domains.scheduling_whatsapp.models import BloqueoAgenda, Turno
from app.domains.security_admin.backups import (
    TMBAK_MAGIC,
    decrypt_tmbak_package,
    encrypt_tmbak_package,
    generate_recovery_key,
    restore_mode1_from_scratch,
)
from app.domains.security_admin.crypto import decrypt_totp_secret
from app.domains.security_admin.models import HistorialBackup, ParametroYBackup, UsuarioInterno
from app.main import create_app


def _pg_tests_enabled() -> bool:
    return os.getenv("CI_VERIFY_POSTGRES") == "true" or os.getenv("RUN_PG_TESTS") == "true"


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> None:
    rate_limiter.reset()


def _login_full(client: TestClient, email: str, password: str = DEFAULT_SEED_PASSWORD) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    if body["status"] == "AUTHENTICATED":
        return str(body["access_token"])
    v_resp = client.post(
        "/api/v1/auth/2fa/verify",
        json={"challenge_token": body["challenge_token"], "code": body["demo_totp_code"]},
    )
    assert v_resp.status_code == 200, v_resp.text
    return str(v_resp.json()["access_token"])


class FakeS3Vault:
    """In-memory S3/MinIO double so Phase 7 backup tests run deterministically in CI without MinIO."""

    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}

    def upload(self, *, bucket: str, key: str, data: bytes, content_type: str, settings: Any = None) -> None:
        self.objects[(bucket, key)] = bytes(data)

    def download(self, *, bucket: str, key: str, settings: Any = None) -> bytes:
        if (bucket, key) not in self.objects:
            raise FileNotFoundError(f"Missing fake S3 object: {bucket}/{key}")
        return self.objects[(bucket, key)]

    def delete(self, *, bucket: str, key: str, settings: Any = None) -> None:
        self.objects.pop((bucket, key), None)

    def exists(self, *, bucket: str, key: str, settings: Any = None) -> bool:
        return (bucket, key) in self.objects


def _patch_backup_storage(vault: FakeS3Vault):
    return (
        patch("app.domains.security_admin.backups.upload_private_object", side_effect=vault.upload),
        patch("app.domains.security_admin.backups.download_private_object", side_effect=vault.download),
        patch("app.domains.security_admin.backups.delete_private_object", side_effect=vault.delete),
        patch("app.domains.security_admin.backups.object_exists", side_effect=vault.exists),
    )


# --- Unit tests (no DB required): Hybrid KDF + AES-256-GCM + HMAC-SHA256 + H-02 ---


def test_tmbak_hybrid_crypto_dual_wrap_opaque_and_tamper_detection() -> None:
    recovery_key = generate_recovery_key()
    assert recovery_key.startswith("TMREC-")

    backup_id = uuid4()
    sample_payload = {
        "schema_version": "20261201_0002",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "tables": {
            "pacientes": [{"id_paciente": str(uuid4()), "dni": "30111222", "nombre_completo": "Maria Lopez"}],
            "pacientes_alergias": [{"sustancia_alergeno": "Penicilina", "severidad": "GRAVE_ANAFILAXIA"}],
        },
        "attachments": {},
        "totp_secrets_plain": {},
    }

    pkg, hmac_hex = encrypt_tmbak_package(
        payload_dict=sample_payload,
        backup_password="BackupStrongPwd!2026",
        app_master_key="SERVER_A_MASTER_KEY_SECRET_VALUE_32CHARS",
        recovery_key=recovery_key,
        backup_id=backup_id,
    )

    assert pkg.startswith(TMBAK_MAGIC)
    assert len(hmac_hex) == 64
    # Must be completely opaque (no plaintext PII or clinical content)
    assert b"Maria Lopez" not in pkg
    assert b"30111222" not in pkg
    assert b"Penicilina" not in pkg

    # 1. Same server unwrap via APP_MASTER_KEY
    unpacked_app = decrypt_tmbak_package(
        package_bytes=pkg,
        backup_password="BackupStrongPwd!2026",
        app_master_key="SERVER_A_MASTER_KEY_SECRET_VALUE_32CHARS",
    )
    assert unpacked_app.unwrapped_via == "app_master_key"
    assert unpacked_app.hmac_hex == hmac_hex
    assert unpacked_app.tables["pacientes"][0]["dni"] == "30111222"

    # 2. New server unwrap via Recovery Key (H-02) with completely different APP_MASTER_KEY
    unpacked_rec = decrypt_tmbak_package(
        package_bytes=pkg,
        backup_password="BackupStrongPwd!2026",
        app_master_key="BRAND_NEW_SERVER_B_MASTER_KEY_DIFFERENT_32CHARS",
        recovery_key=recovery_key,
    )
    assert unpacked_rec.unwrapped_via == "recovery_key"
    assert unpacked_rec.hmac_hex == hmac_hex
    assert unpacked_rec.tables["pacientes_alergias"][0]["sustancia_alergeno"] == "Penicilina"

    # 3. Wrong password fails -> 400
    with pytest.raises(HTTPException) as exc_pwd:
        decrypt_tmbak_package(
            package_bytes=pkg,
            backup_password="WrongPassword123",
            app_master_key="SERVER_A_MASTER_KEY_SECRET_VALUE_32CHARS",
        )
    assert exc_pwd.value.status_code == 400

    # 4. Wrong recovery key fails -> 400 (must NOT silently fall back to APP_MASTER_KEY)
    with pytest.raises(HTTPException) as exc_rec:
        decrypt_tmbak_package(
            package_bytes=pkg,
            backup_password="BackupStrongPwd!2026",
            app_master_key="SERVER_A_MASTER_KEY_SECRET_VALUE_32CHARS",
            recovery_key="TMREC-00000000-00000000-00000000-00000000-00000000-00000000",
        )
    assert exc_rec.value.status_code == 400

    # 5. Different APP_MASTER_KEY without recovery_key fails -> 400
    with pytest.raises(HTTPException) as exc_srv:
        decrypt_tmbak_package(
            package_bytes=pkg,
            backup_password="BackupStrongPwd!2026",
            app_master_key="BRAND_NEW_SERVER_B_MASTER_KEY_DIFFERENT_32CHARS",
        )
    assert exc_srv.value.status_code == 400

    # 6. Tampering 1 bit in ciphertext triggers HMAC-SHA256 integrity failure -> 400
    tampered_body = bytearray(pkg)
    tampered_body[-40] ^= 0xFF
    with pytest.raises(HTTPException) as exc_hmac:
        decrypt_tmbak_package(
            package_bytes=bytes(tampered_body),
            backup_password="BackupStrongPwd!2026",
            app_master_key="SERVER_A_MASTER_KEY_SECRET_VALUE_32CHARS",
        )
    assert exc_hmac.value.status_code == 400
    assert "HMAC-SHA256" in exc_hmac.value.detail

    # 7. Non-.tmbak garbage fails -> 400
    with pytest.raises(HTTPException) as exc_magic:
        decrypt_tmbak_package(
            package_bytes=b"SQL DUMP PLAINTEXT",
            backup_password="BackupStrongPwd!2026",
            app_master_key="SERVER_A_MASTER_KEY_SECRET_VALUE_32CHARS",
        )
    assert exc_magic.value.status_code == 400


# --- PostgreSQL Integration Tests (RF-08, H-02, H-04, RN-03, CA-03) ---


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_phase7_rbac_recovery_key_manual_scheduled_and_retention() -> None:
    with SessionLocal() as db:
        seed_database(db)
        params = db.scalar(select(ParametroYBackup).limit(1))
        if params is not None:
            params.recovery_key_encrypted = None
            params.recovery_key_fingerprint = None
            params.recovery_key_emitted_at = None
            params.backup_auto_password_encrypted = None
            db.add(params)
            db.commit()

    vault = FakeS3Vault()
    app = create_app()
    client = TestClient(app)

    admin_hdr = {"Authorization": f"Bearer {_login_full(client, 'admin@turnosmed.local')}"}
    medico_hdr = {"Authorization": f"Bearer {_login_full(client, 'dr.gomez@turnosmed.local')}"}
    recep_hdr = {"Authorization": f"Bearer {_login_full(client, 'recepcion@turnosmed.local')}"}

    # CA-03: Non-ADMIN roles strictly receive 403 on all backup endpoints
    for hdr in (medico_hdr, recep_hdr):
        assert client.get("/api/v1/admin/backups", headers=hdr).status_code == 403
        assert client.get("/api/v1/admin/backups/recovery-key/status", headers=hdr).status_code == 403
        assert (
            client.post(
                "/api/v1/admin/backups/manual",
                json={"backup_password": "BackupPwd!2026"},
                headers=hdr,
            ).status_code
            == 403
        )

    p1, p2, p3, p4 = _patch_backup_storage(vault)
    with p1, p2, p3, p4:
        # 1. H-02 Recovery Key one-time emission
        st0 = client.get("/api/v1/admin/backups/recovery-key/status", headers=admin_hdr)
        assert st0.status_code == 200
        assert st0.json()["initialized"] is False

        init1 = client.post(
            "/api/v1/admin/backups/recovery-key/initialize",
            json={"force_rotate": False},
            headers=admin_hdr,
        )
        assert init1.status_code == 200, init1.text
        rec_key = init1.json()["recovery_key"]
        assert rec_key.startswith("TMREC-")

        # Second emission without force_rotate -> 409 Conflict
        init_dup = client.post(
            "/api/v1/admin/backups/recovery-key/initialize",
            json={"force_rotate": False},
            headers=admin_hdr,
        )
        assert init_dup.status_code == 409

        # 2. Manual encrypted backup (.tmbak) + download verification (never plaintext)
        m_resp = client.post(
            "/api/v1/admin/backups/manual",
            json={"backup_password": "AdminBackup!2026"},
            headers=admin_hdr,
        )
        assert m_resp.status_code == 201, m_resp.text
        m_body = m_resp.json()
        assert m_body["tipo"] == "MANUAL"
        assert m_body["estado"] == "COMPLETADO"
        assert m_body["conteos_por_tabla"]["pacientes"] >= 5

        dl = client.get(f"/api/v1/admin/backups/{m_body['id_backup']}/download", headers=admin_hdr)
        assert dl.status_code == 200
        assert dl.headers["content-type"].startswith("application/octet-stream")
        assert dl.content.startswith(TMBAK_MAGIC)
        assert b"30111222" not in dl.content
        assert b"Penicilina" not in dl.content

        # 3. Scheduled automatic backup + retention purge
        pwd_resp = client.put(
            "/api/v1/admin/backups/schedule-password",
            json={"backup_password": "AutoSchedule!2026"},
            headers=admin_hdr,
        )
        assert pwd_resp.status_code == 200
        assert pwd_resp.json()["auto_backup_password_configured"] is True

        # Insert an expired automatic backup older than retention window (30 days)
        old_id = uuid4()
        old_key = f"vault/2020/01/turnosmed_{old_id}.tmbak"
        cfg = get_settings()
        vault.objects[(cfg.s3_bucket_backups, old_key)] = b"OLD_ENCRYPTED_BYTES"
        with SessionLocal() as db:
            db.add(
                HistorialBackup(
                    id_backup=old_id,
                    fecha_hora=datetime.now(timezone.utc) - timedelta(days=90),
                    tipo="AUTOMATICO",
                    ruta_boveda=old_key,
                    hash_hmac="0" * 64,
                    tamano_bytes=19,
                    estado="COMPLETADO",
                )
            )
            db.commit()

        sched_resp = client.post("/api/v1/admin/backups/scheduled/run?force=true", headers=admin_hdr)
        assert sched_resp.status_code == 200, sched_resp.text
        sched_body = sched_resp.json()
        assert sched_body["executed"] is True
        assert sched_body["backup"]["tipo"] == "AUTOMATICO"
        assert sched_body["purged_by_retention"] >= 1
        assert (cfg.s3_bucket_backups, old_key) not in vault.objects

        hist = client.get("/api/v1/admin/backups", headers=admin_hdr)
        assert hist.status_code == 200
        hist_ids = {item["id_backup"] for item in hist.json()}
        assert m_body["id_backup"] in hist_ids
        assert sched_body["backup"]["id_backup"] in hist_ids
        assert str(old_id) not in hist_ids


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_phase7_mode2_differential_preview_and_apply_h04_rn03() -> None:
    with SessionLocal() as db:
        seed_database(db)

    vault = FakeS3Vault()
    cfg = get_settings()
    app = create_app()
    client = TestClient(app)
    admin_hdr = {"Authorization": f"Bearer {_login_full(client, 'admin@turnosmed.local')}"}

    # Stage a temporary mutable record (BloqueoAgenda) + a physical S3 attachment binary
    temp_block_id = uuid4()
    att_key: str | None = None
    target_turno_id: UUID | None = None
    orig_turno_estado: str | None = None

    with SessionLocal() as db:
        block_start = datetime.now(timezone.utc) + timedelta(days=25)
        db.add(
            BloqueoAgenda(
                id_bloqueo=temp_block_id,
                id_profesional=MEDICO_GOMEZ_ID,
                fecha_hora_inicio=block_start,
                fecha_hora_fin=block_start + timedelta(hours=1),
                motivo="Bloqueo de prueba Fase 7 Modo 2",
            )
        )
        doc = db.scalar(select(DocumentoAdjunto).limit(1))
        assert doc is not None
        att_key = doc.ruta_storage_privado
        vault.objects[(cfg.s3_bucket_attachments, att_key)] = b"%PDF-1.7\nPhase7Mode2Attachment"

        turno = db.scalar(select(Turno).where(Turno.estado == "RESERVADO").limit(1))
        if turno is None:
            turno = db.scalar(select(Turno).limit(1))
        assert turno is not None
        target_turno_id = turno.id_turno
        orig_turno_estado = turno.estado
        db.commit()

    p1, p2, p3, p4 = _patch_backup_storage(vault)
    try:
        with p1, p2, p3, p4:
            # 1. Take encrypted backup snapshot
            b_resp = client.post(
                "/api/v1/admin/backups/manual",
                json={"backup_password": "Mode2DiffPwd!2026"},
                headers=admin_hdr,
            )
            assert b_resp.status_code == 201, b_resp.text
            backup_id = b_resp.json()["id_backup"]
            assert b_resp.json()["adjuntos_empaquetados"] >= 1

            pkg_bytes = client.get(f"/api/v1/admin/backups/{backup_id}/download", headers=admin_hdr).content

            # 2. Simulate partial data loss + newer operational mutation (H-04) AFTER backup
            with SessionLocal() as db:
                db.execute(delete(BloqueoAgenda).where(BloqueoAgenda.id_bloqueo == temp_block_id))
                t_row = db.get(Turno, target_turno_id)
                assert t_row is not None
                t_row.estado = "CONFIRMADO" if orig_turno_estado != "CONFIRMADO" else "EN_SALA_DE_ESPERA"
                newer_estado = t_row.estado
                t_row.updated_at = datetime.now(timezone.utc) + timedelta(minutes=10)
                db.add(t_row)
                db.commit()

            assert att_key is not None
            vault.objects.pop((cfg.s3_bucket_attachments, att_key), None)

            # 3. Mode 2 Preview: aggregate counts ONLY, zero PII/clinical leakage (CA-03)
            prev = client.post(
                "/api/v1/admin/backups/restore/mode2/preview",
                data={"backup_password": "Mode2DiffPwd!2026"},
                files={"file": ("snapshot.tmbak", pkg_bytes, "application/octet-stream")},
                headers=admin_hdr,
            )
            assert prev.status_code == 200, prev.text
            prev_body = prev.json()
            assert prev_body["hmac_verified"] is True
            assert prev_body["total_faltantes_a_insertar"] >= 1
            assert prev_body["adjuntos_faltantes_a_restaurar"] >= 1

            hce_diff = next(t for t in prev_body["tablas"] if t["tabla"] == "historia_clinica_entradas")
            assert hce_diff["omitidos_por_inmutabilidad_rn03"] >= 1

            # Strict privacy assertion: preview must NOT expose patient names, DNI, or clinical text
            raw_prev_text = prev.text
            assert "30111222" not in raw_prev_text
            assert "Penicilina" not in raw_prev_text
            assert "María López" not in raw_prev_text

            # 4. Mode 2 Apply: restores missing row + missing S3 attachment, preserves newer Turno (H-04)
            apply_resp = client.post(
                "/api/v1/admin/backups/restore/mode2/apply",
                data={"backup_password": "Mode2DiffPwd!2026"},
                files={"file": ("snapshot.tmbak", pkg_bytes, "application/octet-stream")},
                headers=admin_hdr,
            )
            assert apply_resp.status_code == 200, apply_resp.text
            apply_body = apply_resp.json()
            assert apply_body["hmac_verified"] is True
            assert apply_body["registros_insertados"] >= 1
            assert apply_body["adjuntos_restaurados"] >= 1

            with SessionLocal() as db:
                # Missing BloqueoAgenda restored
                restored_block = db.get(BloqueoAgenda, temp_block_id)
                assert restored_block is not None
                assert restored_block.motivo == "Bloqueo de prueba Fase 7 Modo 2"

                # Newer Turno change preserved untouched (H-04)
                active_turno = db.get(Turno, target_turno_id)
                assert active_turno is not None
                assert active_turno.estado == newer_estado

            # Missing S3 attachment binary restored
            assert vault.objects.get((cfg.s3_bucket_attachments, att_key)) == b"%PDF-1.7\nPhase7Mode2Attachment"
    finally:
        with SessionLocal() as db:
            db.execute(delete(BloqueoAgenda).where(BloqueoAgenda.id_bloqueo == temp_block_id))
            if target_turno_id and orig_turno_estado:
                t_row = db.get(Turno, target_turno_id)
                if t_row is not None:
                    t_row.estado = orig_turno_estado
                    t_row.updated_at = datetime.now(timezone.utc)
                    db.add(t_row)
            db.commit()


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_phase7_mode1_disaster_recovery_on_new_server_h02(monkeypatch: pytest.MonkeyPatch) -> None:
    with SessionLocal() as db:
        seed_database(db)

    vault = FakeS3Vault()
    cfg = get_settings()
    orig_master_key = cfg.app_master_key
    app = create_app()
    client = TestClient(app)
    admin_hdr = {"Authorization": f"Bearer {_login_full(client, 'admin@turnosmed.local')}"}

    att_key: str | None = None
    with SessionLocal() as db:
        doc = db.scalar(select(DocumentoAdjunto).limit(1))
        assert doc is not None
        att_key = doc.ruta_storage_privado
        vault.objects[(cfg.s3_bucket_attachments, att_key)] = b"%PDF-1.7\nDisasterRecoveryPdf"
        admin_user = db.scalar(select(UsuarioInterno).where(UsuarioInterno.email == "admin@turnosmed.local"))
        assert admin_user is not None
        admin_user_id = admin_user.id_usuario

    p1, p2, p3, p4 = _patch_backup_storage(vault)
    pkg_bytes: bytes | None = None
    with p1, p2, p3, p4:
        # 1. Emit/rotate physical Recovery Key (H-02) and capture it
        rk_resp = client.post(
            "/api/v1/admin/backups/recovery-key/initialize",
            json={"force_rotate": True},
            headers=admin_hdr,
        )
        assert rk_resp.status_code == 200, rk_resp.text
        recovery_key = rk_resp.json()["recovery_key"]

        # 2. Take full encrypted .tmbak snapshot on original Server A
        b_resp = client.post(
            "/api/v1/admin/backups/manual",
            json={"backup_password": "DisasterPwd!2026"},
            headers=admin_hdr,
        )
        assert b_resp.status_code == 201, b_resp.text
        backup_id = b_resp.json()["id_backup"]
        pkg_bytes = client.get(f"/api/v1/admin/backups/{backup_id}/download", headers=admin_hdr).content

        try:
            # 3. Simulate Server B (brand-new instance with completely different APP_MASTER_KEY)
            monkeypatch.setenv(
                "APP_MASTER_KEY",
                "SERVER_B_BRAND_NEW_INSTANCE_MASTER_KEY_64CHARS_DISASTER_RECOVERY",
            )
            get_settings.cache_clear()

            # Without Recovery Key, Server B MUST fail to decrypt (400)
            fail_resp = client.post(
                "/api/v1/admin/backups/restore/mode1",
                data={"backup_password": "DisasterPwd!2026"},
                files={"file": ("dr.tmbak", pkg_bytes, "application/octet-stream")},
                headers=admin_hdr,
            )
            assert fail_resp.status_code == 400

            # Wipe S3 attachment and add/delete data to prove full Mode 1 reconstruction
            assert att_key is not None
            vault.objects.pop((cfg.s3_bucket_attachments, att_key), None)
            with SessionLocal() as db:
                db.execute(delete(BloqueoAgenda))
                db.commit()

            # 4. Execute Mode 1 Disaster Recovery with backup_password + physical Recovery Key (H-02)
            ok_resp = client.post(
                "/api/v1/admin/backups/restore/mode1",
                data={
                    "backup_password": "DisasterPwd!2026",
                    "recovery_key": recovery_key,
                },
                files={"file": ("dr.tmbak", pkg_bytes, "application/octet-stream")},
                headers=admin_hdr,
            )
            assert ok_resp.status_code == 200, ok_resp.text
            body = ok_resp.json()
            assert body["hmac_verified"] is True
            assert body["unwrapped_via"] == "recovery_key"
            assert body["registros_restaurados_por_tabla"]["pacientes"] >= 5
            assert body["registros_restaurados_por_tabla"]["historia_clinica_entradas"] >= 2
            assert body["adjuntos_restaurados"] >= 1
            assert vault.objects.get((cfg.s3_bucket_attachments, att_key)) == b"%PDF-1.7\nDisasterRecoveryPdf"

            # 5. Verify TOTP secrets were re-encrypted under Server B's APP_MASTER_KEY and triggers are re-enabled
            with SessionLocal() as db:
                restored_doc = db.scalar(select(UsuarioInterno).where(UsuarioInterno.email == "dr.gomez@turnosmed.local"))
                assert restored_doc is not None and restored_doc.secret_2fa is not None
                plain_totp = decrypt_totp_secret(restored_doc.secret_2fa)
                assert len(plain_totp) >= 16

                # Medico-legal RN-03 trigger MUST be active again after Mode 1
                closed_entry = db.scalar(
                    select(HistoriaClinicaEntrada).where(HistoriaClinicaEntrada.estado_entrada == "CERRADA_INMUTABLE").limit(1)
                )
                assert closed_entry is not None
                with pytest.raises(DBAPIError):
                    db.execute(
                        text("UPDATE historia_clinica_entradas SET evolucion_texto = 'tamper' WHERE id_entrada = :eid"),
                        {"eid": closed_entry.id_entrada},
                    )
                db.rollback()

                # Anti-DELETE trigger on basal profile MUST be active again after Mode 1
                with pytest.raises(DBAPIError):
                    db.execute(text("DELETE FROM pacientes_alergias"))
                db.rollback()
        finally:
            # Restore original Server A APP_MASTER_KEY and restore DB state cleanly for subsequent runs
            monkeypatch.setenv("APP_MASTER_KEY", orig_master_key)
            get_settings.cache_clear()
            if pkg_bytes is not None:
                with SessionLocal() as db:
                    actor = db.get(UsuarioInterno, admin_user_id)
                    assert actor is not None
                    restore_mode1_from_scratch(
                        db,
                        backup_password="DisasterPwd!2026",
                        recovery_key=None,
                        backup_id=None,
                        uploaded_bytes=pkg_bytes,
                        actor=actor,
                    )
