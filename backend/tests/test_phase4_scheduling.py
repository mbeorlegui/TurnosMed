from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
import os
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest

from app.core.database import SessionLocal
from app.core.rate_limit import rate_limiter
from app.core.seed import (
    DEFAULT_SEED_PASSWORD,
    ESP_CARDIO_ID,
    ESP_CLINICA_ID,
    MEDICO_GOMEZ_ID,
    MEDICO_PAZ_ID,
    PAC_DIAZ_ID,
    PAC_SOSA_ID,
    seed_database,
)
from app.domains.scheduling_whatsapp.models import (
    AgendaDisponibilidad,
    BloqueoAgenda,
    Especialidad,
    Paciente,
    SesionWhatsAppHandoff,
    Turno,
)
from app.domains.security_admin.crypto import ARGENTINA_TZ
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


def _next_weekday(target_weekday: int, *, min_days_ahead: int = 21) -> date:
    """Return a future date matching target_weekday (0=Mon..6=Sun) far enough to avoid seeded collisions."""
    base = datetime.now(ARGENTINA_TZ).date() + timedelta(days=min_days_ahead)
    offset = (target_weekday - base.weekday()) % 7
    return base + timedelta(days=offset)


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_rf01_admin_specialties_schedules_and_operational_blocks() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)

    admin_hdr = {"Authorization": f"Bearer {_login_full(client, 'admin@turnosmed.local')}"}
    recep_hdr = {"Authorization": f"Bearer {_login_full(client, 'recepcion@turnosmed.local')}"}

    created_esp_id: UUID | None = None
    created_agenda_id: UUID | None = None
    created_block_id: UUID | None = None

    try:
        # 1. Non-ADMIN cannot manage specialties or base schedules
        assert (
            client.post("/api/v1/admin/specialties", headers=recep_hdr, json={"nombre": "Dermatología"}).status_code
            == 403
        )

        # 2. ADMIN creates specialty & base schedule on Saturday (weekday 5) for Dr. Gomez
        esp_name = f"Dermatología {uuid4().hex[:6]}"
        esp_resp = client.post(
            "/api/v1/admin/specialties",
            headers=admin_hdr,
            json={"nombre": esp_name, "descripcion": "Consultorio dermatológico"},
        )
        assert esp_resp.status_code == 201, esp_resp.text
        created_esp_id = UUID(esp_resp.json()["id_especialidad"])

        ag_resp = client.post(
            "/api/v1/admin/schedules",
            headers=admin_hdr,
            json={
                "id_profesional": str(MEDICO_GOMEZ_ID),
                "id_especialidad": str(created_esp_id),
                "dia_semana": 5,
                "hora_inicio": "09:00:00",
                "hora_fin": "11:00:00",
                "duracion_minutos": 30,
            },
        )
        assert ag_resp.status_code == 201, ag_resp.text
        created_agenda_id = UUID(ag_resp.json()["id_agenda"])

        # Overlapping schedule window must return 409
        overlap_resp = client.post(
            "/api/v1/admin/schedules",
            headers=admin_hdr,
            json={
                "id_profesional": str(MEDICO_GOMEZ_ID),
                "id_especialidad": str(created_esp_id),
                "dia_semana": 5,
                "hora_inicio": "10:00:00",
                "hora_fin": "12:00:00",
                "duracion_minutos": 30,
            },
        )
        assert overlap_resp.status_code == 409

        # 3. Public availability shows 4 slots on that future Saturday (09:00, 09:30, 10:00, 10:30)
        sat = _next_weekday(5, min_days_ahead=25)
        avail_before = client.get(
            f"/api/v1/public/availability?fecha_desde={sat.isoformat()}&id_profesional={MEDICO_GOMEZ_ID}"
        )
        assert avail_before.status_code == 200
        assert len(avail_before.json()) == 4

        # 4. Operational block by Reception hides the blocked hour; ADMIN blocked 403
        blk_start = datetime.combine(sat, time(9, 0), tzinfo=ARGENTINA_TZ)
        blk_end = datetime.combine(sat, time(10, 0), tzinfo=ARGENTINA_TZ)
        assert (
            client.post(
                "/api/v1/scheduling/blocks",
                headers=admin_hdr,
                json={
                    "id_profesional": str(MEDICO_GOMEZ_ID),
                    "fecha_hora_inicio": blk_start.isoformat(),
                    "fecha_hora_fin": blk_end.isoformat(),
                    "motivo": "Intento admin",
                },
            ).status_code
            == 403
        )

        blk_resp = client.post(
            "/api/v1/scheduling/blocks",
            headers=recep_hdr,
            json={
                "id_profesional": str(MEDICO_GOMEZ_ID),
                "fecha_hora_inicio": blk_start.isoformat(),
                "fecha_hora_fin": blk_end.isoformat(),
                "motivo": "Ateneo clínico",
            },
        )
        assert blk_resp.status_code == 201, blk_resp.text
        created_block_id = UUID(blk_resp.json()["id_bloqueo"])

        avail_after = client.get(
            f"/api/v1/public/availability?fecha_desde={sat.isoformat()}&id_profesional={MEDICO_GOMEZ_ID}"
        )
        assert avail_after.status_code == 200
        assert len(avail_after.json()) == 2
    finally:
        with SessionLocal() as db:
            if created_block_id:
                b = db.get(BloqueoAgenda, created_block_id)
                if b:
                    db.delete(b)
            if created_agenda_id:
                a = db.get(AgendaDisponibilidad, created_agenda_id)
                if a:
                    db.delete(a)
            if created_esp_id:
                e = db.get(Especialidad, created_esp_id)
                if e:
                    db.delete(e)
            db.commit()


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_patient_quick_registration_and_search_by_dni() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)

    admin_hdr = {"Authorization": f"Bearer {_login_full(client, 'admin@turnosmed.local')}"}
    recep_hdr = {"Authorization": f"Bearer {_login_full(client, 'recepcion@turnosmed.local')}"}

    unique_dni = f"45{uuid4().int % 1000000:06d}"
    created_patient_id: UUID | None = None

    try:
        # CA-03: ADMIN cannot access patients
        assert client.get("/api/v1/patients", headers=admin_hdr).status_code == 403

        create_resp = client.post(
            "/api/v1/patients",
            headers=recep_hdr,
            json={
                "dni": unique_dni,
                "nombre_completo": "Martina Quiroga",
                "telefono_whatsapp": "+5491160001234",
                "obra_social_prepaga": "OSDE 210",
            },
        )
        assert create_resp.status_code == 201, create_resp.text
        created_patient_id = UUID(create_resp.json()["id_paciente"])

        # Duplicate DNI returns 409
        dup_resp = client.post(
            "/api/v1/patients",
            headers=recep_hdr,
            json={
                "dni": unique_dni,
                "nombre_completo": "Duplicado",
                "telefono_whatsapp": "+5491160009999",
            },
        )
        assert dup_resp.status_code == 409

        # Indexed DNI search finds exact patient
        search_resp = client.get(f"/api/v1/patients?dni={unique_dni}", headers=recep_hdr)
        assert search_resp.status_code == 200
        assert len(search_resp.json()) == 1
        assert search_resp.json()[0]["nombre_completo"] == "Martina Quiroga"
    finally:
        with SessionLocal() as db:
            if created_patient_id:
                p = db.get(Paciente, created_patient_id)
                if p:
                    db.delete(p)
                    db.commit()


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_ca01_atomic_concurrent_hold_ttl_expiration_and_rn06_cancel() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)

    # Pick a clean future Monday for Dr. Gomez (Cardiology: Mon 09:00-13:00 every 30m)
    monday = _next_weekday(0, min_days_ahead=35)
    target_slot = datetime.combine(monday, time(10, 0), tzinfo=ARGENTINA_TZ)

    created_turnos: list[UUID] = []
    created_handoffs: list[UUID] = []

    try:
        # 1. CA-01: Two concurrent channels (WEB & WHATSAPP) compete for the exact same 10:00 slot
        def _attempt_hold(canal: str, dni: str, nombre: str) -> tuple[int, dict]:
            local_client = TestClient(app)
            r = local_client.post(
                "/api/v1/public/appointments/hold",
                json={
                    "dni": dni,
                    "nombre_completo": nombre,
                    "telefono_whatsapp": "+5491155009900",
                    "id_profesional": str(MEDICO_GOMEZ_ID),
                    "id_especialidad": str(ESP_CARDIO_ID),
                    "fecha_hora_inicio": target_slot.isoformat(),
                    "canal_origen": canal,
                },
            )
            return r.status_code, r.json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_attempt_hold, "WEB", "22104551", "Roberto Díaz")
            f2 = pool.submit(_attempt_hold, "WHATSAPP", "34519870", "Laura Sosa")
            res1 = f1.result()
            res2 = f2.result()

        statuses = sorted([res1[0], res2[0]])
        assert statuses == [201, 409], f"Expected atomic 201 + 409 collision, got {res1}, {res2}"

        winner = res1[1] if res1[0] == 201 else res2[1]
        loser = res2[1] if res1[0] == 201 else res1[1]

        winner_id = UUID(winner["id_turno"])
        created_turnos.append(winner_id)
        assert winner["estado"] == "SOLICITADO"
        assert winner["es_sobreturno"] is False
        assert winner["bloqueo_expira_en"] is not None
        assert len(loser["detail"]["next_available_slots"]) >= 1

        # 2. RN-02: Expire the 5-minute TTL lock -> confirm-hold returns 410 Gone and releases slot
        with SessionLocal() as db:
            t = db.get(Turno, winner_id)
            assert t is not None
            t.bloqueo_expira_en = datetime.now(timezone.utc) - timedelta(seconds=10)
            db.commit()

        expired_confirm = client.post(
            f"/api/v1/public/appointments/{winner_id}/confirm-hold",
            json={"dni": winner["paciente_dni"]},
        )
        assert expired_confirm.status_code == 410

        # 3. Now another patient can book that released slot and confirm it (SOLICITADO -> RESERVADO -> CONFIRMADO)
        rebook = client.post(
            "/api/v1/public/appointments/hold",
            json={
                "dni": "34519870",
                "nombre_completo": "Laura Sosa",
                "telefono_whatsapp": "+5491155001105",
                "id_profesional": str(MEDICO_GOMEZ_ID),
                "id_especialidad": str(ESP_CARDIO_ID),
                "fecha_hora_inicio": target_slot.isoformat(),
                "canal_origen": "WEB",
            },
        )
        assert rebook.status_code == 201, rebook.text
        rebook_id = UUID(rebook.json()["id_turno"])
        created_turnos.append(rebook_id)

        conf = client.post(
            f"/api/v1/public/appointments/{rebook_id}/confirm-hold",
            json={"dni": "34519870"},
        )
        assert conf.status_code == 200
        assert conf.json()["estado"] == "RESERVADO"

        att = client.post(
            f"/api/v1/public/appointments/{rebook_id}/confirm-attendance",
            json={"dni": "34519870"},
        )
        assert att.status_code == 200
        assert att.json()["estado"] == "CONFIRMADO"

        # 4. RN-06: > 24h away cancels automatically; < 24h away blocks & creates Handoff ticket (CA-02)
        far_cancel = client.post(
            f"/api/v1/public/appointments/{rebook_id}/cancel",
            json={"dni": "34519870", "motivo": "Cambio de viaje"},
        )
        assert far_cancel.status_code == 200
        assert far_cancel.json()["cancelled_automatically"] is True
        assert far_cancel.json()["estado"] == "CANCELADO"

        # Create a near-term appointment (8h from now) to verify CA-02 late cancellation handoff
        near_id = uuid4()
        with SessionLocal() as db:
            db.add(
                Turno(
                    id_turno=near_id,
                    id_paciente=PAC_SOSA_ID,
                    id_profesional=MEDICO_GOMEZ_ID,
                    id_especialidad=ESP_CARDIO_ID,
                    fecha_hora_inicio=datetime.now(timezone.utc) + timedelta(hours=8),
                    duracion_minutos=30,
                    es_sobreturno=False,
                    canal_origen="WHATSAPP",
                    estado="CONFIRMADO",
                )
            )
            db.commit()
        created_turnos.append(near_id)

        late_cancel = client.post(
            f"/api/v1/public/appointments/{near_id}/cancel",
            json={"dni": "34519870", "motivo": "No llego"},
        )
        assert late_cancel.status_code == 200
        late_body = late_cancel.json()
        assert late_body["cancelled_automatically"] is False
        assert late_body["handoff_created"] is True
        assert late_body["handoff_session_id"] is not None
        created_handoffs.append(UUID(late_body["handoff_session_id"]))
    finally:
        with SessionLocal() as db:
            for h_id in created_handoffs:
                h = db.get(SesionWhatsAppHandoff, h_id)
                if h:
                    db.delete(h)
            for t_id in created_turnos:
                t = db.get(Turno, t_id)
                if t:
                    db.delete(t)
            db.commit()


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_rn01_sobreturno_waiting_room_lifecycle_and_h03_cancel_day() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)

    admin_hdr = {"Authorization": f"Bearer {_login_full(client, 'admin@turnosmed.local')}"}
    recep_hdr = {"Authorization": f"Bearer {_login_full(client, 'recepcion@turnosmed.local')}"}
    medico_hdr = {"Authorization": f"Bearer {_login_full(client, 'dra.paz@turnosmed.local')}"}
    other_medico_hdr = {"Authorization": f"Bearer {_login_full(client, 'dr.gomez@turnosmed.local')}"}

    created_turnos: list[UUID] = []
    created_blocks: list[UUID] = []
    created_handoffs: list[UUID] = []

    try:
        # 1. RN-01: Reception books normal slot and then a sobreturno on the exact same slot
        tue = _next_weekday(1, min_days_ahead=42)
        slot_10 = datetime.combine(tue, time(10, 0), tzinfo=ARGENTINA_TZ)

        normal_resp = client.post(
            "/api/v1/appointments",
            headers=recep_hdr,
            json={
                "id_paciente": str(PAC_DIAZ_ID),
                "id_profesional": str(MEDICO_PAZ_ID),
                "id_especialidad": str(ESP_CLINICA_ID),
                "fecha_hora_inicio": slot_10.isoformat(),
                "duracion_minutos": 20,
                "es_sobreturno": False,
            },
        )
        assert normal_resp.status_code == 201, normal_resp.text
        normal_id = UUID(normal_resp.json()["id_turno"])
        created_turnos.append(normal_id)

        # Duplicate normal fails 409, but es_sobreturno=True succeeds
        dup_normal = client.post(
            "/api/v1/appointments",
            headers=recep_hdr,
            json={
                "id_paciente": str(PAC_SOSA_ID),
                "id_profesional": str(MEDICO_PAZ_ID),
                "id_especialidad": str(ESP_CLINICA_ID),
                "fecha_hora_inicio": slot_10.isoformat(),
                "duracion_minutos": 20,
                "es_sobreturno": False,
            },
        )
        assert dup_normal.status_code == 409

        sobre_resp = client.post(
            "/api/v1/appointments",
            headers=recep_hdr,
            json={
                "id_paciente": str(PAC_SOSA_ID),
                "id_profesional": str(MEDICO_PAZ_ID),
                "id_especialidad": str(ESP_CLINICA_ID),
                "fecha_hora_inicio": slot_10.isoformat(),
                "duracion_minutos": 20,
                "es_sobreturno": True,
            },
        )
        assert sobre_resp.status_code == 201, sobre_resp.text
        sobre_id = UUID(sobre_resp.json()["id_turno"])
        created_turnos.append(sobre_id)
        assert sobre_resp.json()["es_sobreturno"] is True

        # 2. RF-05 Waiting Room & 9-state machine transitions
        chk = client.post(f"/api/v1/waiting-room/{normal_id}/check-in", headers=recep_hdr)
        assert chk.status_code == 200
        assert chk.json()["estado"] == "EN_SALA_DE_ESPERA"
        assert chk.json()["hora_llegada_sala"] is not None

        wr = client.get(f"/api/v1/waiting-room?fecha={tue.isoformat()}&id_profesional={MEDICO_PAZ_ID}", headers=recep_hdr)
        assert wr.status_code == 200
        assert any(item["id_turno"] == str(normal_id) for item in wr.json()["en_sala_de_espera"])
        assert client.get(f"/api/v1/waiting-room?fecha={tue.isoformat()}", headers=admin_hdr).status_code == 403

        # BUG-24: Another physician cannot call or finish MEDICO_PAZ's appointment (403)
        assert client.post(f"/api/v1/waiting-room/{normal_id}/call", headers=other_medico_hdr).status_code == 403

        called = client.post(f"/api/v1/waiting-room/{normal_id}/call", headers=medico_hdr)
        assert called.status_code == 200
        assert called.json()["estado"] == "EN_ATENCION"

        # Reception and other doctors cannot finish MEDICO_PAZ's consultation
        assert client.post(f"/api/v1/waiting-room/{normal_id}/finish", headers=recep_hdr).status_code == 403
        assert client.post(f"/api/v1/waiting-room/{normal_id}/finish", headers=other_medico_hdr).status_code == 403
        finished = client.post(f"/api/v1/waiting-room/{normal_id}/finish", headers=medico_hdr)
        assert finished.status_code == 200
        assert finished.json()["estado"] == "FINALIZADO"

        # Terminal state rejects further transitions
        invalid = client.post(
            f"/api/v1/appointments/{normal_id}/transition",
            headers=medico_hdr,
            json={"nuevo_estado": "CANCELADO"},
        )
        assert invalid.status_code == 409

        # 3. H-03: Cancelar Jornada por Imprevisto affects remaining active appointments (sobre_id + another slot)
        slot_1020 = datetime.combine(tue, time(10, 20), tzinfo=ARGENTINA_TZ)
        extra_resp = client.post(
            "/api/v1/appointments",
            headers=recep_hdr,
            json={
                "id_paciente": str(PAC_DIAZ_ID),
                "id_profesional": str(MEDICO_PAZ_ID),
                "id_especialidad": str(ESP_CLINICA_ID),
                "fecha_hora_inicio": slot_1020.isoformat(),
                "duracion_minutos": 20,
                "es_sobreturno": False,
            },
        )
        assert extra_resp.status_code == 201
        extra_id = UUID(extra_resp.json()["id_turno"])
        created_turnos.append(extra_id)

        cancel_day = client.post(
            "/api/v1/scheduling/cancel-day",
            headers=recep_hdr,
            json={
                "id_profesional": str(MEDICO_PAZ_ID),
                "fecha": tue.isoformat(),
                "motivo": "Licencia médica imprevista de la profesional",
            },
        )
        assert cancel_day.status_code == 200, cancel_day.text
        cd_body = cancel_day.json()
        assert cd_body["turnos_afectados"] == 2  # sobre_id + extra_id (normal_id was already FINALIZADO)
        created_blocks.append(UUID(cd_body["id_bloqueo_creado"]))
        for n in cd_body["notificaciones_prioritarias"]:
            created_handoffs.append(UUID(n["handoff_session_id"]))

        # Verify public availability for that cancelled day is now empty
        avail_cancelled = client.get(
            f"/api/v1/public/availability?fecha_desde={tue.isoformat()}&id_profesional={MEDICO_PAZ_ID}"
        )
        assert avail_cancelled.status_code == 200
        assert avail_cancelled.json() == []
    finally:
        with SessionLocal() as db:
            for h_id in created_handoffs:
                h = db.get(SesionWhatsAppHandoff, h_id)
                if h:
                    db.delete(h)
            for b_id in created_blocks:
                b = db.get(BloqueoAgenda, b_id)
                if b:
                    db.delete(b)
            for t_id in created_turnos:
                t = db.get(Turno, t_id)
                if t:
                    db.delete(t)
            db.commit()
