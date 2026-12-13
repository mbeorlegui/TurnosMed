"""Automated regression test suite covering QA & Security fixes (BUG-07, BUG-12..14, BUG-18, BUG-20..29)."""

import asyncio
from datetime import date, datetime, time, timedelta, timezone
import io
import os
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile
from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.rate_limit import SlidingWindowRateLimiter, rate_limiter
from app.core.seed import (
    DEFAULT_SEED_PASSWORD,
    ESP_CARDIO_ID,
    ESP_CLINICA_ID,
    MEDICO_GOMEZ_ID,
    MEDICO_PAZ_ID,
    PAC_DIAZ_ID,
    PAC_LOPEZ_ID,
    PAC_SOSA_ID,
    seed_database,
)
from app.domains.clinical_hce.models import DocumentoAdjunto, HistoriaClinicaEntrada
from app.domains.clinical_hce.router import _read_attachment_bounded
from app.domains.clinical_hce.schemas import AntecedenteCreate
from app.domains.scheduling_whatsapp.models import BloqueoAgenda, SesionWhatsAppHandoff, Turno
from app.domains.scheduling_whatsapp.router import _mask_dni
from app.domains.security_admin.crypto import (
    ARGENTINA_TZ,
    generate_totp_secret,
    get_current_totp_code,
    reset_totp_replay_cache,
    verify_and_consume_totp_code,
)
from app.domains.security_admin.models import AuditoriaAccesoHCE, ParametroYBackup, UsuarioInterno
from app.domains.security_admin.router import _read_upload_bounded
from app.main import create_app


def _pg_tests_enabled() -> bool:
    return os.getenv("CI_VERIFY_POSTGRES") == "true" or os.getenv("RUN_PG_TESTS") == "true"


def _next_weekday(target_weekday: int, *, min_days_ahead: int = 14) -> date:
    d = datetime.now(ARGENTINA_TZ).date() + timedelta(days=min_days_ahead)
    while d.weekday() != target_weekday:
        d += timedelta(days=1)
    return d


@pytest.fixture(autouse=True)
def _reset_security_caches() -> None:
    rate_limiter.reset()
    reset_totp_replay_cache()


def _login_full(client: TestClient, email: str, password: str = DEFAULT_SEED_PASSWORD) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    if body["status"] == "AUTHENTICATED":
        return str(body["access_token"])
    assert body["status"] == "2FA_REQUIRED", body
    v_resp = client.post(
        "/api/v1/auth/2fa/verify",
        json={"challenge_token": body["challenge_token"], "code": body["demo_totp_code"]},
    )
    assert v_resp.status_code == 200, v_resp.text
    return str(v_resp.json()["access_token"])


# ==============================================================================
# 1. Pure Unit Tests (run without PostgreSQL)
# ==============================================================================


def test_bug18_antecedente_fecha_aproximada_validation() -> None:
    # Valid formats
    assert AntecedenteCreate(categoria="MEDICO", descripcion="HTA crónica", fecha_aproximada="2019").fecha_aproximada == "2019"
    assert AntecedenteCreate(categoria="MEDICO", descripcion="HTA crónica", fecha_aproximada="5/2021").fecha_aproximada == "05/2021"
    assert AntecedenteCreate(categoria="MEDICO", descripcion="HTA crónica", fecha_aproximada="2021-5").fecha_aproximada == "2021-05"
    assert AntecedenteCreate(categoria="QUIRURGICO", descripcion="Cirugía", fecha_aproximada="15/03/2020").fecha_aproximada == "15/03/2020"
    assert AntecedenteCreate(categoria="QUIRURGICO", descripcion="Cirugía", fecha_aproximada="2020-03-15").fecha_aproximada == "2020-03-15"
    assert AntecedenteCreate(categoria="FAMILIAR", descripcion="DBT2", fecha_aproximada="   ").fecha_aproximada is None

    # Invalid / non-existent / future dates must fail validation
    for bad_date in ("99/99/2099", "31/02/2020", "2099", "1850", "13/2020", "2099-01-01", "hace mucho"):
        with pytest.raises(ValidationError):
            AntecedenteCreate(categoria="MEDICO", descripcion="Prueba inválida", fecha_aproximada=bad_date)


def test_bug20_whatsapp_simulator_blocked_when_demo_mode_disabled_and_dni_masked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert _mask_dni("28451990") == "*****990"
    assert _mask_dni("12") == "***"
    assert _mask_dni(None) is None

    monkeypatch.setenv("DEMO_MODE", "false")
    get_settings.cache_clear()
    try:
        app = create_app()
        client = TestClient(app)

        r_msg = client.post(
            "/api/v1/whatsapp/simulator/message",
            json={"telefono_whatsapp": "+5491155550101", "mensaje": "Hola"},
        )
        assert r_msg.status_code == 403

        r_sess = client.get(
            "/api/v1/whatsapp/simulator/session",
            params={"telefono_whatsapp": "+5491155550101"},
        )
        assert r_sess.status_code == 403
    finally:
        get_settings.cache_clear()


def test_bug21_rate_limiter_prunes_keys_and_ignores_spoofed_xff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Bounded memory growth check
    limiter = SlidingWindowRateLimiter(window_seconds=60, max_keys=50)
    for idx in range(1200):
        limiter.check(f"ip:198.51.100.{idx}", limit=5)
    assert len(limiter._buckets) <= 50

    # Middleware ignores X-Forwarded-For when trust_proxy_headers=False
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_IP_PER_MINUTE", "2")
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "false")
    get_settings.cache_clear()
    try:
        app = create_app()
        client = TestClient(app)
        assert client.get("/api/v1/security/status").status_code == 200
        assert client.get("/api/v1/security/status").status_code == 200
        assert client.get("/api/v1/security/status", headers={"X-Forwarded-For": "1.2.3.4"}).status_code == 429
    finally:
        get_settings.cache_clear()
        rate_limiter.reset()


def test_bug27_totp_anti_replay_blocks_code_reuse() -> None:
    secret = generate_totp_secret()
    code = get_current_totp_code(secret)
    user_id = uuid4()

    assert verify_and_consume_totp_code(user_id, secret, code) is True
    assert verify_and_consume_totp_code(user_id, secret, code) is False


def test_bug29_bounded_upload_readers_reject_oversized_streams() -> None:
    oversized_attachment = UploadFile(filename="big.pdf", file=io.BytesIO(b"A" * (10 * 1024 * 1024 + 128)))
    with pytest.raises(HTTPException) as exc_att:
        asyncio.run(_read_attachment_bounded(oversized_attachment))
    assert exc_att.value.status_code == 413

    oversized_backup = UploadFile(filename="big.tmbak", file=io.BytesIO(b"B" * 2048))
    with pytest.raises(HTTPException) as exc_bak:
        asyncio.run(_read_upload_bounded(oversized_backup, max_bytes=1024))
    assert exc_bak.value.status_code == 413


# ==============================================================================
# 2. PostgreSQL Integration Regression Tests (CI & Docker)
# ==============================================================================


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_bug07_seed_uses_clean_reception_names_without_fixed_abac_suffixes() -> None:
    with SessionLocal() as db:
        seed_database(db)
        ana = db.query(UsuarioInterno).filter_by(email="recepcion@turnosmed.local").one()
        lucas = db.query(UsuarioInterno).filter_by(email="recepcion.hce@turnosmed.local").one()
        assert ana.nombre_completo == "Ana Gómez"
        assert lucas.nombre_completo == "Lucas Medina"


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_bug12_bug13_bug20_whatsapp_single_handoff_hold_retention_and_masked_session() -> None:
    with SessionLocal() as db:
        seed_database(db)
        params = db.get(ParametroYBackup, 1)
        assert params is not None
        params.modo_whatsapp = "HIBRIDO"
        params.motor_bot = "REGLAS"
        params.horas_limite_cancelacion_bot = 24
        db.commit()

    app = create_app()
    client = TestClient(app)
    recep_hdr = {"Authorization": f"Bearer {_login_full(client, 'recepcion@turnosmed.local')}"}

    phone_hold = f"+5491177{uuid4().int % 1000000:06d}"
    phone_cancel = f"+5491178{uuid4().int % 1000000:06d}"
    created_sessions: list[UUID] = []
    created_turnos: list[UUID] = []

    try:
        # --- BUG-13: Hold retention when user sends "1" instead of OMITIR/CANCELAR ---
        r1 = client.post("/api/v1/whatsapp/simulator/message", json={"telefono_whatsapp": phone_hold, "mensaje": "28451990"})
        assert r1.status_code == 200
        created_sessions.append(UUID(r1.json()["id_sesion"]))

        # BUG-20: Public simulator session masks DNI and hides id_paciente
        s_resp = client.get("/api/v1/whatsapp/simulator/session", params={"telefono_whatsapp": phone_hold})
        assert s_resp.status_code == 200
        assert s_resp.json()["id_paciente"] is None
        assert s_resp.json()["paciente_dni"] == "*****990"

        r2 = client.post("/api/v1/whatsapp/simulator/message", json={"telefono_whatsapp": phone_hold, "mensaje": "1"})
        assert r2.status_code == 200
        r3 = client.post("/api/v1/whatsapp/simulator/message", json={"telefono_whatsapp": phone_hold, "mensaje": "1"})
        assert r3.status_code == 200 and "5 minutos" in r3.json()["respuesta"]

        # Capture pending hold id for cleanup
        s_hold = client.get("/api/v1/whatsapp/simulator/session", params={"telefono_whatsapp": phone_hold}).json()
        hold_id = UUID(s_hold["resumen_contexto"]["pending_hold_id"])
        created_turnos.append(hold_id)

        # Sending "1" while hold is pending must NOT abandon hold flow
        r_invalid = client.post("/api/v1/whatsapp/simulator/message", json={"telefono_whatsapp": phone_hold, "mensaje": "1"})
        assert r_invalid.status_code == 200
        assert "pendiente de confirmación" in r_invalid.json()["respuesta"].lower()
        assert "OMITIR y confirmar" in r_invalid.json()["quick_options"]

        # Confirming afterwards succeeds cleanly
        r_ok = client.post("/api/v1/whatsapp/simulator/message", json={"telefono_whatsapp": phone_hold, "mensaje": "OMITIR y confirmar"})
        assert r_ok.status_code == 200
        assert "RESERVADO" in r_ok.json()["respuesta"]

        # --- BUG-12: Late cancellation (<24h) via WhatsApp creates exactly ONE Handoff ticket ---
        near_turno_id = uuid4()
        with SessionLocal() as db:
            db.add(
                Turno(
                    id_turno=near_turno_id,
                    id_paciente=PAC_SOSA_ID,
                    id_profesional=MEDICO_GOMEZ_ID,
                    id_especialidad=ESP_CARDIO_ID,
                    fecha_hora_inicio=datetime.now(timezone.utc) + timedelta(hours=5),
                    duracion_minutos=30,
                    es_sobreturno=True,
                    canal_origen="WHATSAPP",
                    estado="RESERVADO",
                )
            )
            db.commit()
        created_turnos.append(near_turno_id)

        before_tickets = client.get("/api/v1/handoff/tickets?estado_ticket=ABIERTO", headers=recep_hdr).json()
        before_sosa = [t for t in before_tickets if t["id_paciente"] == str(PAC_SOSA_ID) and t["es_alerta_cancelacion_tardia"]]

        rc1 = client.post("/api/v1/whatsapp/simulator/message", json={"telefono_whatsapp": phone_cancel, "mensaje": "34519870"})
        assert rc1.status_code == 200
        created_sessions.append(UUID(rc1.json()["id_sesion"]))

        rc2 = client.post("/api/v1/whatsapp/simulator/message", json={"telefono_whatsapp": phone_cancel, "mensaje": "3"})
        assert rc2.status_code == 200
        assert rc2.json()["handoff_triggered"] is True

        after_tickets = client.get("/api/v1/handoff/tickets?estado_ticket=ABIERTO", headers=recep_hdr).json()
        after_sosa = [t for t in after_tickets if t["id_paciente"] == str(PAC_SOSA_ID) and t["es_alerta_cancelacion_tardia"]]
        assert len(after_sosa) - len(before_sosa) == 1
    finally:
        with SessionLocal() as db:
            for sid in created_sessions:
                s = db.get(SesionWhatsAppHandoff, sid)
                if s:
                    db.delete(s)
            for tid in created_turnos:
                t = db.get(Turno, tid)
                if t:
                    db.delete(t)
            db.commit()


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_bug14_bug24_internal_appointment_validation_and_cross_doctor_isolation() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)

    recep_hdr = {"Authorization": f"Bearer {_login_full(client, 'recepcion@turnosmed.local')}"}
    gomez_hdr = {"Authorization": f"Bearer {_login_full(client, 'dr.gomez@turnosmed.local')}"}
    paz_hdr = {"Authorization": f"Bearer {_login_full(client, 'dra.paz@turnosmed.local')}"}

    created_turnos: list[UUID] = []
    created_blocks: list[UUID] = []

    try:
        # BUG-14: Past date rejected (400)
        past_dt = datetime.now(ARGENTINA_TZ) - timedelta(days=3)
        past_resp = client.post(
            "/api/v1/appointments",
            headers=recep_hdr,
            json={
                "id_paciente": str(PAC_DIAZ_ID),
                "id_profesional": str(MEDICO_GOMEZ_ID),
                "id_especialidad": str(ESP_CARDIO_ID),
                "fecha_hora_inicio": past_dt.isoformat(),
                "duracion_minutos": 30,
                "es_sobreturno": False,
            },
        )
        assert past_resp.status_code == 400

        # BUG-14: Regular appointment outside doctor's schedule (03:00 on Thursday for Dr. Gómez) rejected (400)
        thu = _next_weekday(3, min_days_ahead=20)
        off_hours = datetime.combine(thu, time(3, 0), tzinfo=ARGENTINA_TZ)
        off_resp = client.post(
            "/api/v1/appointments",
            headers=recep_hdr,
            json={
                "id_paciente": str(PAC_DIAZ_ID),
                "id_profesional": str(MEDICO_GOMEZ_ID),
                "id_especialidad": str(ESP_CARDIO_ID),
                "fecha_hora_inicio": off_hours.isoformat(),
                "duracion_minutos": 30,
                "es_sobreturno": False,
            },
        )
        assert off_resp.status_code == 400

        # BUG-24: Dr. Gómez cannot cancel Dra. Paz's day (H-03) or create/delete blocks on Dra. Paz's agenda
        assert (
            client.post(
                "/api/v1/scheduling/cancel-day",
                headers=gomez_hdr,
                json={"id_profesional": str(MEDICO_PAZ_ID), "fecha": thu.isoformat(), "motivo": "Intento cruzado"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/scheduling/blocks",
                headers=gomez_hdr,
                json={
                    "id_profesional": str(MEDICO_PAZ_ID),
                    "fecha_hora_inicio": datetime.combine(thu, time(10, 0), tzinfo=ARGENTINA_TZ).isoformat(),
                    "fecha_hora_fin": datetime.combine(thu, time(12, 0), tzinfo=ARGENTINA_TZ).isoformat(),
                    "motivo": "Bloqueo cruzado",
                },
            ).status_code
            == 403
        )

        # Dra. Paz creates her own block; Dr. Gómez gets 403 trying to delete it
        paz_blk = client.post(
            "/api/v1/scheduling/blocks",
            headers=paz_hdr,
            json={
                "id_profesional": str(MEDICO_PAZ_ID),
                "fecha_hora_inicio": datetime.combine(thu, time(12, 0), tzinfo=ARGENTINA_TZ).isoformat(),
                "fecha_hora_fin": datetime.combine(thu, time(13, 0), tzinfo=ARGENTINA_TZ).isoformat(),
                "motivo": "Congreso propio",
            },
        )
        assert paz_blk.status_code == 201
        blk_id = UUID(paz_blk.json()["id_bloqueo"])
        created_blocks.append(blk_id)

        assert client.delete(f"/api/v1/scheduling/blocks/{blk_id}", headers=gomez_hdr).status_code == 403
    finally:
        with SessionLocal() as db:
            for bid in created_blocks:
                b = db.get(BloqueoAgenda, bid)
                if b:
                    db.delete(b)
            for tid in created_turnos:
                t = db.get(Turno, tid)
                if t:
                    db.delete(t)
            db.commit()


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_bug23_bug25_bug27_bug29_hce_draft_ownership_audit_public_attachments_and_2fa_rollover() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)

    gomez_hdr = {"Authorization": f"Bearer {_login_full(client, 'dr.gomez@turnosmed.local')}"}
    paz_hdr = {"Authorization": f"Bearer {_login_full(client, 'dra.paz@turnosmed.local')}"}

    created_entries: list[UUID] = []
    created_turnos: list[UUID] = []
    created_docs: list[UUID] = []

    try:
        # --- BUG-23 & BUG-29: Draft ownership enforcement + ACTUALIZAR_BORRADOR_HCE audit ---
        draft_resp = client.post(
            f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/evolutions/draft",
            headers=gomez_hdr,
            json={"motivo_consulta": "Control BUG-23", "evolucion_texto": "Borrador del Dr. Gómez."},
        )
        assert draft_resp.status_code == 201
        draft_id = UUID(draft_resp.json()["id_entrada"])
        created_entries.append(draft_id)

        # Dra. Paz receives 403 on edit, autosave and close of Dr. Gómez's draft
        assert (
            client.put(
                f"/api/v1/clinical/evolutions/{draft_id}",
                headers=paz_hdr,
                json={"evolucion_texto": "Alteración cruzada"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/evolutions/autosave-timeout",
                headers=paz_hdr,
                json={"id_entrada": str(draft_id), "evolucion_texto": "Autosave cruzado", "cerrar_sesion": False},
            ).status_code
            == 403
        )
        assert client.post(f"/api/v1/clinical/evolutions/{draft_id}/close", headers=paz_hdr).status_code == 403

        # Author editing own draft succeeds and writes ACTUALIZAR_BORRADOR_HCE audit entry (BUG-29)
        ok_edit = client.put(
            f"/api/v1/clinical/evolutions/{draft_id}",
            headers=gomez_hdr,
            json={"evolucion_texto": "Borrador actualizado por autor."},
        )
        assert ok_edit.status_code == 200
        with SessionLocal() as db:
            assert (
                db.query(AuditoriaAccesoHCE)
                .filter_by(accion="ACTUALIZAR_BORRADOR_HCE", id_usuario=MEDICO_GOMEZ_ID)
                .count()
                >= 1
            )

        # --- BUG-25: Public attachment upload rejects CLINICO and inactive appointments ---
        cancelled_turno = uuid4()
        active_turno = uuid4()
        with SessionLocal() as db:
            db.add(
                Turno(
                    id_turno=cancelled_turno,
                    id_paciente=PAC_LOPEZ_ID,
                    id_profesional=MEDICO_GOMEZ_ID,
                    id_especialidad=ESP_CARDIO_ID,
                    fecha_hora_inicio=datetime.now(timezone.utc) + timedelta(days=30),
                    duracion_minutos=30,
                    es_sobreturno=True,
                    canal_origen="WEB",
                    estado="CANCELADO",
                )
            )
            db.add(
                Turno(
                    id_turno=active_turno,
                    id_paciente=PAC_LOPEZ_ID,
                    id_profesional=MEDICO_PAZ_ID,
                    id_especialidad=ESP_CLINICA_ID,
                    fecha_hora_inicio=datetime.now(timezone.utc) + timedelta(days=31),
                    duracion_minutos=20,
                    es_sobreturno=True,
                    canal_origen="WEB",
                    estado="RESERVADO",
                )
            )
            db.commit()
        created_turnos.extend([cancelled_turno, active_turno])

        with patch("app.domains.clinical_hce.service.upload_private_object"):
            # CLINICO category forbidden on public channel
            r_clin = client.post(
                f"/api/v1/public/appointments/{active_turno}/attachments",
                data={"dni": "28451990", "categoria": "CLINICO", "canal": "WEB"},
                files={"file": ("estudio.pdf", b"%PDF-1.7\ndata", "application/pdf")},
            )
            assert r_clin.status_code == 403

            # Cancelled appointment rejected with 409
            r_inactive = client.post(
                f"/api/v1/public/appointments/{cancelled_turno}/attachments",
                data={"dni": "28451990", "categoria": "ADMINISTRATIVO", "canal": "WEB"},
                files={"file": ("carnet.jpg", b"\xff\xd8\xff\xe0jpg", "image/jpeg")},
            )
            assert r_inactive.status_code == 409

        # --- BUG-27: Daily 2FA midnight rollover invalidates active session ---
        with SessionLocal() as db:
            paz = db.get(UsuarioInterno, MEDICO_PAZ_ID)
            assert paz is not None
            paz.fecha_ultimo_2fa_exitoso = datetime.now(ARGENTINA_TZ).date() - timedelta(days=1)
            db.commit()

        rollover = client.get("/api/v1/auth/me", headers=paz_hdr)
        assert rollover.status_code == 401
        assert rollover.headers.get("x-session-expired-reason") == "daily_2fa_required"
    finally:
        with SessionLocal() as db:
            paz = db.get(UsuarioInterno, MEDICO_PAZ_ID)
            if paz is not None:
                paz.fecha_ultimo_2fa_exitoso = datetime.now(ARGENTINA_TZ).date()
            for did in created_docs:
                d = db.get(DocumentoAdjunto, did)
                if d:
                    db.delete(d)
            for eid in created_entries:
                e = db.get(HistoriaClinicaEntrada, eid)
                if e:
                    db.delete(e)
            for tid in created_turnos:
                t = db.get(Turno, tid)
                if t:
                    db.delete(t)
            db.commit()
