from datetime import datetime, timedelta, timezone
import os
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.core.database import SessionLocal
from app.core.privacy import anonymize_slots_for_external_llm, sanitize_audit_metadata_for_admin
from app.core.rate_limit import rate_limiter
from app.core.seed import (
    DEFAULT_SEED_PASSWORD,
    MEDICO_PAZ_ID,
    seed_database,
)
from app.domains.security_admin.crypto import (
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_totp_secret,
    get_current_totp_code,
    hash_password,
    reset_totp_replay_cache,
    verify_and_consume_totp_code,
    verify_totp_code,
)
from app.domains.security_admin.dependencies import (
    HandoffUser,
    HCEReadUser,
    HCEWriteUser,
    OperationalAgendaUser,
)
from app.domains.security_admin.models import (
    AuditoriaAccesoHCE,
    ParametroYBackup,
    UsuarioInterno,
    UsuarioPasswordHistorial,
)
from app.main import create_app


def _pg_tests_enabled() -> bool:
    return os.getenv("CI_VERIFY_POSTGRES") == "true" or os.getenv("RUN_PG_TESTS") == "true"


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> None:
    rate_limiter.reset()
    reset_totp_replay_cache()


def _login_full(client: TestClient, email: str, password: str = DEFAULT_SEED_PASSWORD) -> str:
    """Authenticate a seeded user completing daily 2FA if required and return Bearer access token."""
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    if body["status"] == "AUTHENTICATED":
        return str(body["access_token"])

    assert body["status"] == "2FA_REQUIRED", body
    assert body["demo_totp_code"] is not None
    v_resp = client.post(
        "/api/v1/auth/2fa/verify",
        json={"challenge_token": body["challenge_token"], "code": body["demo_totp_code"]},
    )
    assert v_resp.status_code == 200, v_resp.text
    v_body = v_resp.json()
    assert v_body["status"] == "AUTHENTICATED"
    return str(v_body["access_token"])


# --- Unit tests (no DB required) ---


def test_totp_secret_aes256_gcm_roundtrip_and_verification() -> None:
    plain = generate_totp_secret()
    encrypted = encrypt_totp_secret(plain)
    assert encrypted.startswith("enc:v1:")
    assert plain not in encrypted
    assert decrypt_totp_secret(encrypted) == plain

    code = get_current_totp_code(plain)
    assert verify_totp_code(plain, code) is True
    assert verify_totp_code(plain, "000000") is False

    # BUG-27: TOTP anti-replay rejects reusing the same 6-digit code within the window
    uid = uuid4()
    assert verify_and_consume_totp_code(uid, plain, code) is True
    assert verify_and_consume_totp_code(uid, plain, code) is False


def test_owasp_api3_production_secrets_validation() -> None:
    bad_cfg = Settings(app_env="production", jwt_secret_key="CHANGE_ME_BAD", app_master_key="short")
    with pytest.raises(RuntimeError, match="OWASP API3"):
        bad_cfg.validate_production_secrets()

    good_cfg = Settings(
        app_env="production",
        jwt_secret_key="a" * 48,
        app_master_key="b" * 48,
    )
    good_cfg.validate_production_secrets()


def test_privacy_ley25326_sanitization_and_slot_anonymization() -> None:
    cleaned = sanitize_audit_metadata_for_admin(
        {
            "id_paciente": "30000000-0000-0000-0000-000000000001",
            "dni": "22104551",
            "evolucion_texto": "Nota clínica sensible",
            "path": "/api/v1/clinical/hce",
            "rol": "ADMIN",
        }
    )
    assert "id_paciente" not in cleaned
    assert cleaned["dni"] == "[REDACTED]"
    assert cleaned["evolucion_texto"] == "[REDACTED]"
    assert cleaned["path"] == "/api/v1/clinical/hce"
    assert cleaned["rol"] == "ADMIN"

    anon_slots = anonymize_slots_for_external_llm(
        [
            {
                "id_profesional": "prof-1",
                "profesional_nombre": "Dr. Gómez",
                "especialidad": "Cardiología",
                "fecha_hora_inicio": "2026-12-05T10:00:00-03:00",
                "duracion_minutos": 30,
                "dni_paciente": "28451990",
                "alergias": ["Penicilina"],
            }
        ]
    )
    assert anon_slots == [
        {
            "id_profesional": "prof-1",
            "profesional_nombre": "Dr. Gómez",
            "especialidad": "Cardiología",
            "fecha_hora_inicio": "2026-12-05T10:00:00-03:00",
            "duracion_minutos": 30,
        }
    ]


def test_owasp_api4_rate_limiting_blocks_excessive_requests_and_exempts_health(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_IP_PER_MINUTE", "3")
    get_settings.cache_clear()
    try:
        app = create_app()
        client = TestClient(app)

        for _ in range(3):
            ok = client.get("/api/v1/security/status")
            assert ok.status_code == 200
            assert "x-ratelimit-limit" in ok.headers

        blocked = client.get("/api/v1/security/status")
        assert blocked.status_code == 429
        assert "retry-after" in blocked.headers

        # BUG-21: Spoofing X-Forwarded-For must NOT bypass IP rate limit when trust_proxy_headers=False
        spoofed = client.get("/api/v1/security/status", headers={"X-Forwarded-For": "203.0.113.99"})
        assert spoofed.status_code == 429

        # /api/health must remain exempt from rate limits for probes
        health = client.get("/api/health")
        assert health.status_code == 200
    finally:
        get_settings.cache_clear()
        rate_limiter.reset()


# --- PostgreSQL Integration Tests (RF-08, RN-07, CA-03) ---


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_daily_2fa_login_logout_and_same_day_relogin() -> None:
    with SessionLocal() as db:
        seed_database(db)
        user = db.query(UsuarioInterno).filter_by(email="recepcion@turnosmed.local").one()
        user.fecha_ultimo_2fa_exitoso = None
        user.ultima_actividad = None
        db.commit()

    app = create_app()
    client = TestClient(app)

    # 1. Wrong password -> 401
    bad = client.post("/api/v1/auth/login", json={"email": "recepcion@turnosmed.local", "password": "WrongPassword1"})
    assert bad.status_code == 401

    # 2. First login of the day -> 2FA_REQUIRED
    first = client.post(
        "/api/v1/auth/login",
        json={"email": "recepcion@turnosmed.local", "password": DEFAULT_SEED_PASSWORD},
    )
    assert first.status_code == 200
    body1 = first.json()
    assert body1["status"] == "2FA_REQUIRED"
    assert body1["challenge_token"]
    assert body1["demo_totp_code"]

    # 3. Invalid 2FA code -> 401
    bad_2fa = client.post(
        "/api/v1/auth/2fa/verify",
        json={"challenge_token": body1["challenge_token"], "code": "000000"},
    )
    assert bad_2fa.status_code == 401

    # 4. Valid 2FA code -> AUTHENTICATED
    ok_2fa = client.post(
        "/api/v1/auth/2fa/verify",
        json={"challenge_token": body1["challenge_token"], "code": body1["demo_totp_code"]},
    )
    assert ok_2fa.status_code == 200
    token = ok_2fa.json()["access_token"]
    assert token

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "recepcion@turnosmed.local"

    # 5. Logout invalidates token
    lo = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert lo.status_code == 200
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401

    # 6. Same-day relogin skips 2FA (password only) and BUG-22 keeps pre-logout token revoked
    second = client.post(
        "/api/v1/auth/login",
        json={"email": "recepcion@turnosmed.local", "password": DEFAULT_SEED_PASSWORD},
    )
    assert second.status_code == 200
    assert second.json()["status"] == "AUTHENTICATED"
    new_token = second.json()["access_token"]
    assert new_token
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_token}"}).status_code == 200
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_inactivity_warning_at_28m_and_timeout_expiration_at_30m() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)
    token = _login_full(client, "dr.gomez@turnosmed.local")
    headers = {"Authorization": f"Bearer {token}"}

    # Simulate 28 min 30 sec idle -> warning_active=True, does NOT reset ultima_actividad
    with SessionLocal() as db:
        doc = db.query(UsuarioInterno).filter_by(email="dr.gomez@turnosmed.local").one()
        doc.ultima_actividad = datetime.now(timezone.utc) - timedelta(minutes=28, seconds=30)
        db.commit()

    st = client.get("/api/v1/auth/session-status", headers=headers)
    assert st.status_code == 200
    st_body = st.json()
    assert st_body["warning_active"] is True
    assert st_body["timeout_minutes"] == 30
    assert st_body["warning_minutes"] == 28
    assert st_body["remaining_seconds"] <= 95

    # Simulate 31 min idle -> expired 401 + inactivity_timeout header
    with SessionLocal() as db:
        doc = db.query(UsuarioInterno).filter_by(email="dr.gomez@turnosmed.local").one()
        doc.ultima_actividad = datetime.now(timezone.utc) - timedelta(minutes=31)
        db.commit()

    expired = client.get("/api/v1/auth/me", headers=headers)
    assert expired.status_code == 401
    assert expired.headers.get("x-session-expired-reason") == "inactivity_timeout"


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_password_expiration_and_history_reuse_block() -> None:
    with SessionLocal() as db:
        seed_database(db)
        doc = db.get(UsuarioInterno, MEDICO_PAZ_ID)
        assert doc is not None
        doc.fecha_ultimo_cambio_pwd = datetime.now(timezone.utc) - timedelta(days=95)
        doc.fecha_ultimo_2fa_exitoso = datetime.now(timezone.utc).date()
        db.commit()

    app = create_app()
    client = TestClient(app)

    try:
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "dra.paz@turnosmed.local", "password": DEFAULT_SEED_PASSWORD},
        )
        assert resp.status_code == 200
        body = resp.json()
        if body["status"] == "2FA_REQUIRED":
            resp = client.post(
                "/api/v1/auth/2fa/verify",
                json={"challenge_token": body["challenge_token"], "code": body["demo_totp_code"]},
            )
            body = resp.json()

        assert body["status"] == "PASSWORD_EXPIRED"
        pwd_token = body["password_change_token"]
        assert pwd_token

        # Reusing current/recent password must fail with 400
        reuse = client.post(
            "/api/v1/auth/change-password",
            json={
                "current_password": DEFAULT_SEED_PASSWORD,
                "new_password": DEFAULT_SEED_PASSWORD,
                "password_change_token": pwd_token,
            },
        )
        assert reuse.status_code == 400

        # Valid new password succeeds and returns active access_token
        new_pwd = f"NuevaClave!{uuid4().hex[:6]}A9"
        ok = client.post(
            "/api/v1/auth/change-password",
            json={
                "current_password": DEFAULT_SEED_PASSWORD,
                "new_password": new_pwd,
                "password_change_token": pwd_token,
            },
        )
        assert ok.status_code == 200, ok.text
        assert ok.json()["status"] == "AUTHENTICATED"
        assert ok.json()["access_token"]
    finally:
        # Restore seeded password, timestamp, and clean up test history rows
        with SessionLocal() as db:
            doc = db.get(UsuarioInterno, MEDICO_PAZ_ID)
            if doc is not None:
                restored_hash = hash_password(DEFAULT_SEED_PASSWORD)
                doc.hash_password = restored_hash
                doc.fecha_ultimo_cambio_pwd = datetime.now(timezone.utc)
                db.query(UsuarioPasswordHistorial).filter_by(id_usuario=MEDICO_PAZ_ID).delete()
                db.add(UsuarioPasswordHistorial(id_usuario=MEDICO_PAZ_ID, hash_password=restored_hash))
                db.commit()


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_ca03_rbac_abac_matrix_admin_audit_and_rn07_user_creation() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()

    # Mount minimal test-only probes on this app instance to exercise all 4 RBAC/ABAC dependencies
    @app.get("/api/v1/agenda/_probe")
    def _probe_agenda(_: OperationalAgendaUser) -> dict[str, str]:
        return {"ok": "agenda"}

    @app.get("/api/v1/handoff/_probe")
    def _probe_handoff(_: HandoffUser) -> dict[str, str]:
        return {"ok": "handoff"}

    @app.get("/api/v1/clinical/_probe-read")
    def _probe_hce_read(_: HCEReadUser) -> dict[str, str]:
        return {"ok": "hce_read"}

    @app.post("/api/v1/clinical/_probe-write")
    def _probe_hce_write(_: HCEWriteUser) -> dict[str, str]:
        return {"ok": "hce_write"}

    client = TestClient(app)

    admin_hdr = {"Authorization": f"Bearer {_login_full(client, 'admin@turnosmed.local')}"}
    medico_hdr = {"Authorization": f"Bearer {_login_full(client, 'dr.gomez@turnosmed.local')}"}
    recep_hdr = {"Authorization": f"Bearer {_login_full(client, 'recepcion@turnosmed.local')}"}
    recep_hce_hdr = {"Authorization": f"Bearer {_login_full(client, 'recepcion.hce@turnosmed.local')}"}

    # --- CA-03: ADMIN receives 403 on ALL operational & clinical paths (including BUG-28 public availability) ---
    for path in (
        "/api/v1/patients",
        "/api/v1/agenda/_probe",
        "/api/v1/waiting-room",
        "/api/v1/handoff/_probe",
        "/api/v1/clinical/_probe-read",
        "/api/v1/public/availability?fecha_desde=2026-12-15",
    ):
        assert client.get(path, headers=admin_hdr).status_code == 403
    assert client.post("/api/v1/clinical/_probe-write", headers=admin_hdr).status_code == 403

    # --- Non-ADMIN blocked 403 on Admin endpoints ---
    for hdr in (medico_hdr, recep_hdr, recep_hce_hdr):
        assert client.get("/api/v1/admin/users", headers=hdr).status_code == 403
        assert client.get("/api/v1/admin/parameters", headers=hdr).status_code == 403

    # --- RECEPCIONISTA standard: agenda & handoff OK, HCE read/write 403 ---
    assert client.get("/api/v1/agenda/_probe", headers=recep_hdr).status_code == 200
    assert client.get("/api/v1/handoff/_probe", headers=recep_hdr).status_code == 200
    assert client.get("/api/v1/clinical/_probe-read", headers=recep_hdr).status_code == 403
    assert client.post("/api/v1/clinical/_probe-write", headers=recep_hdr).status_code == 403

    # --- Personal Autorizado HCE (ABAC permiso_hce_especial=true): HCE read 200, HCE write 403 ---
    assert client.get("/api/v1/agenda/_probe", headers=recep_hce_hdr).status_code == 200
    assert client.get("/api/v1/handoff/_probe", headers=recep_hce_hdr).status_code == 200
    assert client.get("/api/v1/clinical/_probe-read", headers=recep_hce_hdr).status_code == 200
    assert client.post("/api/v1/clinical/_probe-write", headers=recep_hce_hdr).status_code == 403

    # --- MEDICO: agenda 200, handoff 403, HCE read 200, HCE write 200 ---
    assert client.get("/api/v1/agenda/_probe", headers=medico_hdr).status_code == 200
    assert client.get("/api/v1/handoff/_probe", headers=medico_hdr).status_code == 403
    assert client.get("/api/v1/clinical/_probe-read", headers=medico_hdr).status_code == 200
    assert client.post("/api/v1/clinical/_probe-write", headers=medico_hdr).status_code == 200

    # --- ADMIN User Management & RN-07 ---
    no_mat = client.post(
        "/api/v1/admin/users",
        headers=admin_hdr,
        json={
            "email": f"nomat_{uuid4().hex[:8]}@turnosmed.local",
            "nombre_completo": "Dr. Sin Matricula",
            "password": "Password123!",
            "rol": "MEDICO",
        },
    )
    assert no_mat.status_code == 422

    dup_mat = client.post(
        "/api/v1/admin/users",
        headers=admin_hdr,
        json={
            "email": f"dup_{uuid4().hex[:8]}@turnosmed.local",
            "nombre_completo": "Dr. Matricula Repetida",
            "password": "Password123!",
            "rol": "MEDICO",
            "numero_matricula": "MN-114520",
        },
    )
    assert dup_mat.status_code == 409

    created_email = f"dr.nuevo_{uuid4().hex[:8]}@turnosmed.local"
    ok_doc = client.post(
        "/api/v1/admin/users",
        headers=admin_hdr,
        json={
            "email": created_email,
            "nombre_completo": "Dra. Sofía Méndez",
            "password": "Password123!",
            "rol": "MEDICO",
            "numero_matricula": f"MN-{uuid4().hex[:6].upper()}",
        },
    )
    assert ok_doc.status_code == 201
    created_id = ok_doc.json()["id_usuario"]

    # BUG-26: Newly created non-seed users must NOT receive demo_totp_code in login response
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": created_email, "password": "Password123!"},
    )
    assert new_login.status_code == 200
    assert new_login.json()["status"] == "2FA_REQUIRED"
    assert new_login.json()["demo_totp_code"] is None
    assert new_login.json()["demo_otpauth_uri"] is None

    # BUG-26: ADMIN cannot deactivate themselves
    self_deact = client.patch(
        "/api/v1/admin/users/10000000-0000-0000-0000-000000000001",
        headers=admin_hdr,
        json={"activo": False},
    )
    assert self_deact.status_code == 400

    # Clean up test user
    with SessionLocal() as db:
        u = db.get(UsuarioInterno, UUID(created_id))
        if u is not None:
            db.delete(u)
            db.commit()

    # --- ADMIN Technical Audit & Telemetry (strictly zero id_paciente / PII) ---
    audit_resp = client.get("/api/v1/admin/audit?accion=INTENTO_403&limit=20", headers=admin_hdr)
    assert audit_resp.status_code == 200
    events = audit_resp.json()
    assert len(events) >= 1
    for ev in events:
        assert "id_paciente" not in ev
        assert "id_paciente" not in ev["metadata"]

    telemetry_resp = client.get("/api/v1/admin/telemetry", headers=admin_hdr)
    assert telemetry_resp.status_code == 200
    assert "metrics" in telemetry_resp.json()
    assert "recent_events" in telemetry_resp.json()

    # --- ADMIN Parameters update ---
    p_resp = client.put(
        "/api/v1/admin/parameters",
        headers=admin_hdr,
        json={"horas_limite_cancelacion_bot": 12, "motor_bot": "LLM"},
    )
    assert p_resp.status_code == 200
    assert p_resp.json()["horas_limite_cancelacion_bot"] == 12
    assert p_resp.json()["motor_bot"] == "LLM"

    # Restore default parameters
    with SessionLocal() as db:
        params = db.get(ParametroYBackup, 1)
        if params is not None:
            params.horas_limite_cancelacion_bot = 24
            params.motor_bot = "REGLAS"
            db.commit()
        assert db.query(AuditoriaAccesoHCE).filter_by(accion="INTENTO_403").count() >= 1
