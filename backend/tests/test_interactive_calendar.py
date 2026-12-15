"""Tests for Interactive Monthly Calendar endpoints (Option B): operational summary, public anonymous calendar and CA-03."""

from datetime import datetime, timedelta
import os
from uuid import UUID

from fastapi.testclient import TestClient
import pytest

from app.core.database import SessionLocal
from app.core.rate_limit import rate_limiter
from app.core.seed import (
    DEFAULT_SEED_PASSWORD,
    ESP_CARDIO_ID,
    MEDICO_GOMEZ_ID,
    MEDICO_PAZ_ID,
    seed_database,
)
from app.domains.scheduling_whatsapp.models import AgendaDisponibilidad, AgendaExcepcionDia, Turno
from app.domains.security_admin.crypto import ARGENTINA_TZ, reset_totp_replay_cache
from app.main import create_app


def _pg_tests_enabled() -> bool:
    return os.getenv("CI_VERIFY_POSTGRES") == "true" or os.getenv("RUN_PG_TESTS") == "true"


@pytest.fixture(autouse=True)
def _reset_caches() -> None:
    rate_limiter.reset()
    reset_totp_replay_cache()


def _login(client: TestClient, email: str, password: str = DEFAULT_SEED_PASSWORD) -> str:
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


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_interactive_calendar_operational_public_and_ca03_segregation() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)

    admin_hdr = {"Authorization": f"Bearer {_login(client, 'admin@turnosmed.local')}"}
    recep_hdr = {"Authorization": f"Bearer {_login(client, 'recepcion@turnosmed.local')}"}
    gomez_hdr = {"Authorization": f"Bearer {_login(client, 'dr.gomez@turnosmed.local')}"}

    target_date = (datetime.now(ARGENTINA_TZ) + timedelta(days=20)).date()
    year = target_date.year
    month = target_date.month

    # 1. CA-03: ADMIN receives 403 Forbidden on both operational and public calendar endpoints
    r_admin_op = client.get(
        "/api/v1/scheduling/calendar-summary",
        params={"year": year, "month": month},
        headers=admin_hdr,
    )
    assert r_admin_op.status_code == 403

    r_admin_pub = client.get(
        "/api/v1/public/availability/calendar",
        params={"year": year, "month": month},
        headers=admin_hdr,
    )
    assert r_admin_pub.status_code == 403

    # 2. Operational summary for Receptionist returns full month with occupied & free counts
    r_recep = client.get(
        "/api/v1/scheduling/calendar-summary",
        params={"year": year, "month": month},
        headers=recep_hdr,
    )
    assert r_recep.status_code == 200
    body_recep = r_recep.json()
    assert body_recep["year"] == year
    assert body_recep["month"] == month
    assert len(body_recep["days"]) >= 28
    assert any(d["slots_libres"] > 0 for d in body_recep["days"])

    # 3. Cross-doctor isolation: MEDICO querying with Dra. Paz's id_profesional still only sees own Mon/Wed/Fri schedule
    r_gomez = client.get(
        "/api/v1/scheduling/calendar-summary",
        params={"year": year, "month": month, "id_profesional": str(MEDICO_PAZ_ID)},
        headers=gomez_hdr,
    )
    assert r_gomez.status_code == 200
    gomez_days = r_gomez.json()["days"]
    # Dr. Gómez works Mon(0), Wed(2), Fri(4); Dra. Paz works Tue(1), Thu(3)
    for d in gomez_days:
        wd = datetime.fromisoformat(d["fecha"]).weekday()
        if wd in (1, 3):
            assert d["tiene_agenda"] is False
        elif wd in (0, 2, 4):
            assert d["tiene_agenda"] is True

    # 4. Public calendar endpoint requires no auth and exposes ZERO occupied/patient data (Ley 25.326)
    r_pub = client.get(
        "/api/v1/public/availability/calendar",
        params={
            "year": year,
            "month": month,
            "id_profesional": str(MEDICO_GOMEZ_ID),
            "id_especialidad": str(ESP_CARDIO_ID),
        },
    )
    assert r_pub.status_code == 200
    pub_days = r_pub.json()["days"]
    assert len(pub_days) >= 28
    assert any(d["slots_libres"] > 0 for d in pub_days)
    for d in pub_days:
        assert set(d.keys()) == {"fecha", "slots_libres", "tiene_agenda"}


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_doctor_general_schedule_and_extended_date_overrides_affect_availability_and_booking() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)

    admin_hdr = {"Authorization": f"Bearer {_login(client, 'admin@turnosmed.local')}"}
    recep_hdr = {"Authorization": f"Bearer {_login(client, 'recepcion@turnosmed.local')}"}
    gomez_hdr = {"Authorization": f"Bearer {_login(client, 'dr.gomez@turnosmed.local')}"}
    paz_hdr = {"Authorization": f"Bearer {_login(client, 'dra.paz@turnosmed.local')}"}

    # Find a future Tuesday (Dr. Gómez does NOT work Tuesdays in seed: Mon/Wed/Fri only)
    base_day = (datetime.now(ARGENTINA_TZ) + timedelta(days=25)).date()
    while base_day.weekday() != 1:
        base_day += timedelta(days=1)
    # Extend across Tue, Wed, Thu (3 days)
    end_day = base_day + timedelta(days=2)
    off_day = base_day + timedelta(days=3)  # Friday (normally a working day for Dr. Gómez)

    created_override_ids: list[UUID] = []
    created_turno_ids: list[UUID] = []

    try:
        # 1. RBAC: ADMIN and RECEPCIONISTA are forbidden (403) from doctor self-service schedule endpoints
        assert client.get("/api/v1/scheduling/my-schedules", headers=admin_hdr).status_code == 403
        assert client.get("/api/v1/scheduling/my-schedules", headers=recep_hdr).status_code == 403
        assert client.get("/api/v1/scheduling/my-schedule-overrides", headers=recep_hdr).status_code == 403

        # 2. Doctor configures general weekly schedule (adds Saturday 09:00-11:00 without replacing existing Mon/Wed/Fri)
        r_gen = client.put(
            "/api/v1/scheduling/my-schedules/general",
            headers=gomez_hdr,
            json={
                "id_especialidad": str(ESP_CARDIO_ID),
                "dias_semana": [5],
                "hora_inicio": "09:00:00",
                "hora_fin": "11:00:00",
                "duracion_minutos": 30,
                "reemplazar_existentes": False,
            },
        )
        assert r_gen.status_code == 200, r_gen.text
        sat_windows = [w for w in r_gen.json() if w["dia_semana"] == 5]
        assert len(sat_windows) == 1

        # 3. Doctor configures a custom override for Tuesday and extends it through Thursday (15:00-17:00)
        r_ov = client.post(
            "/api/v1/scheduling/my-schedule-overrides",
            headers=gomez_hdr,
            json={
                "fecha_inicio": base_day.isoformat(),
                "fecha_fin": end_day.isoformat(),
                "solo_dias_laborables": True,
                "no_atiende": False,
                "id_especialidad": str(ESP_CARDIO_ID),
                "hora_inicio": "15:00:00",
                "hora_fin": "17:00:00",
                "duracion_minutos": 30,
                "motivo": "Consultorio vespertino especial",
            },
        )
        assert r_ov.status_code == 201, r_ov.text
        ov_list = r_ov.json()
        assert len(ov_list) == 3
        for ov in ov_list:
            created_override_ids.append(UUID(ov["id_excepcion"]))

        # Cross-doctor delete must be blocked (403)
        assert (
            client.delete(
                f"/api/v1/scheduling/my-schedule-overrides/{created_override_ids[0]}",
                headers=paz_hdr,
            ).status_code
            == 403
        )

        # Availability on Tuesday (base_day) now includes Dr. Gómez 15:00..16:30 (4 slots) alongside Dra. Paz!
        r_avail = client.get(
            "/api/v1/public/availability",
            params={
                "fecha_desde": base_day.isoformat(),
                "fecha_hasta": base_day.isoformat(),
                "id_profesional": str(MEDICO_GOMEZ_ID),
            },
        )
        assert r_avail.status_code == 200
        gomez_slots = r_avail.json()
        assert len(gomez_slots) == 4
        assert gomez_slots[0]["fecha_hora_inicio"].startswith(f"{base_day.isoformat()}T15:00")

        # Availability for ALL doctors on Tuesday includes BOTH Dr. Gómez AND Dra. Paz!
        r_all = client.get(
            "/api/v1/public/availability",
            params={"fecha_desde": base_day.isoformat(), "fecha_hasta": base_day.isoformat()},
        )
        assert r_all.status_code == 200
        prof_ids_seen = {s["id_profesional"] for s in r_all.json()}
        assert str(MEDICO_GOMEZ_ID) in prof_ids_seen
        assert str(MEDICO_PAZ_ID) in prof_ids_seen

        # Calendar summary marks base_day as horario_especial=True with 4 free slots for Dr. Gómez
        r_cal = client.get(
            "/api/v1/scheduling/calendar-summary",
            params={"year": base_day.year, "month": base_day.month},
            headers=gomez_hdr,
        )
        assert r_cal.status_code == 200
        day_item = next(d for d in r_cal.json()["days"] if d["fecha"] == base_day.isoformat())
        assert day_item["horario_especial"] is True
        assert day_item["slots_libres"] == 4

        # Booking a public hold inside the overridden 15:00 slot succeeds (201)
        r_hold = client.post(
            "/api/v1/public/appointments/hold",
            json={
                "dni": "30999888",
                "nombre_completo": "Paciente Override",
                "telefono_whatsapp": "+5491166667777",
                "id_profesional": str(MEDICO_GOMEZ_ID),
                "id_especialidad": str(ESP_CARDIO_ID),
                "fecha_hora_inicio": f"{base_day.isoformat()}T15:00:00-03:00",
                "canal_origen": "WEB",
            },
        )
        assert r_hold.status_code == 201, r_hold.text
        created_turno_ids.append(UUID(r_hold.json()["id_turno"]))

        # 4. Marking Friday (off_day) as no_atiende=True removes all free slots and rejects bookings (400)
        r_off = client.post(
            "/api/v1/scheduling/my-schedule-overrides",
            headers=gomez_hdr,
            json={
                "fecha_inicio": off_day.isoformat(),
                "no_atiende": True,
                "duracion_minutos": 30,
                "motivo": "Jornada académica",
            },
        )
        assert r_off.status_code == 201, r_off.text
        created_override_ids.append(UUID(r_off.json()[0]["id_excepcion"]))

        r_off_avail = client.get(
            "/api/v1/public/availability",
            params={
                "fecha_desde": off_day.isoformat(),
                "fecha_hasta": off_day.isoformat(),
                "id_profesional": str(MEDICO_GOMEZ_ID),
            },
        )
        assert r_off_avail.status_code == 200
        assert r_off_avail.json() == []

        r_off_hold = client.post(
            "/api/v1/public/appointments/hold",
            json={
                "dni": "30999888",
                "nombre_completo": "Paciente Override",
                "telefono_whatsapp": "+5491166667777",
                "id_profesional": str(MEDICO_GOMEZ_ID),
                "id_especialidad": str(ESP_CARDIO_ID),
                "fecha_hora_inicio": f"{off_day.isoformat()}T09:00:00-03:00",
                "canal_origen": "WEB",
            },
        )
        assert r_off_hold.status_code == 400

        # Public calendar also reflects overrides (Tuesday has slots_libres > 0; Friday no_atiende has 0)
        r_pub_cal = client.get(
            "/api/v1/public/availability/calendar",
            params={
                "year": base_day.year,
                "month": base_day.month,
                "id_profesional": str(MEDICO_GOMEZ_ID),
            },
        )
        assert r_pub_cal.status_code == 200
        pub_by_date = {d["fecha"]: d for d in r_pub_cal.json()["days"]}
        assert pub_by_date[base_day.isoformat()]["slots_libres"] == 3  # 4 minus the 1 held at 15:00
        if off_day.month == base_day.month:
            assert pub_by_date[off_day.isoformat()]["slots_libres"] == 0

        # Operational calendar marks no_atiende day as bloqueado=True and horario_especial=True
        r_cal_off = client.get(
            "/api/v1/scheduling/calendar-summary",
            params={"year": off_day.year, "month": off_day.month},
            headers=gomez_hdr,
        )
        assert r_cal_off.status_code == 200
        off_summary = next(d for d in r_cal_off.json()["days"] if d["fecha"] == off_day.isoformat())
        assert off_summary["bloqueado"] is True
        assert off_summary["horario_especial"] is True
        assert off_summary["slots_libres"] == 0

        # 5. Listing my overrides with date range + upserting same date + weekend skipping + deleting override restores general schedule
        r_list_ov = client.get(
            "/api/v1/scheduling/my-schedule-overrides",
            params={"fecha_desde": base_day.isoformat(), "fecha_hasta": off_day.isoformat()},
            headers=gomez_hdr,
        )
        assert r_list_ov.status_code == 200
        assert len(r_list_ov.json()) == 4

        # Upsert same date (base_day) updates existing row in-place rather than duplicating
        r_upsert = client.post(
            "/api/v1/scheduling/my-schedule-overrides",
            headers=gomez_hdr,
            json={
                "fecha_inicio": base_day.isoformat(),
                "no_atiende": False,
                "id_especialidad": str(ESP_CARDIO_ID),
                "hora_inicio": "16:00:00",
                "hora_fin": "18:00:00",
                "duracion_minutos": 30,
                "motivo": "Horario reajustado",
            },
        )
        assert r_upsert.status_code == 201
        assert UUID(r_upsert.json()[0]["id_excepcion"]) == created_override_ids[0]

        # Extending across a Fri..Mon range with solo_dias_laborables=True skips Saturday and Sunday (only 2 days)
        fri_start = off_day
        mon_end = off_day + timedelta(days=3)
        r_wk = client.post(
            "/api/v1/scheduling/my-schedule-overrides",
            headers=gomez_hdr,
            json={
                "fecha_inicio": fri_start.isoformat(),
                "fecha_fin": mon_end.isoformat(),
                "solo_dias_laborables": True,
                "no_atiende": True,
                "duracion_minutos": 30,
                "motivo": "Solo laborables test",
            },
        )
        assert r_wk.status_code == 201
        wk_dates = [o["fecha"] for o in r_wk.json()]
        assert wk_dates == [fri_start.isoformat(), mon_end.isoformat()]
        for o in r_wk.json():
            oid = UUID(o["id_excepcion"])
            if oid not in created_override_ids:
                created_override_ids.append(oid)

        # Validation 422 checks (inverted time range, >60-day extension, inverted dates)
        assert (
            client.post(
                "/api/v1/scheduling/my-schedule-overrides",
                headers=gomez_hdr,
                json={
                    "fecha_inicio": base_day.isoformat(),
                    "fecha_fin": (base_day + timedelta(days=70)).isoformat(),
                    "no_atiende": True,
                    "duracion_minutos": 30,
                },
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/scheduling/my-schedule-overrides",
                headers=gomez_hdr,
                json={
                    "fecha_inicio": base_day.isoformat(),
                    "no_atiende": False,
                    "id_especialidad": str(ESP_CARDIO_ID),
                    "hora_inicio": "17:00:00",
                    "hora_fin": "15:00:00",
                    "duracion_minutos": 30,
                },
            ).status_code
            == 422
        )

        # Deleting Friday no_atiende override restores Dr. Gómez's general Friday 09:00-13:00 availability!
        off_ov_id = next(o["id_excepcion"] for o in r_wk.json() if o["fecha"] == off_day.isoformat())
        assert (
            client.delete(
                f"/api/v1/scheduling/my-schedule-overrides/{off_ov_id}",
                headers=gomez_hdr,
            ).status_code
            == 204
        )
        r_restored = client.get(
            "/api/v1/public/availability",
            params={
                "fecha_desde": off_day.isoformat(),
                "fecha_hasta": off_day.isoformat(),
                "id_profesional": str(MEDICO_GOMEZ_ID),
            },
        )
        assert r_restored.status_code == 200
        assert len(r_restored.json()) > 0
        assert r_restored.json()[0]["fecha_hora_inicio"].startswith(f"{off_day.isoformat()}T09:00")
    finally:
        with SessionLocal() as db:
            for tid in created_turno_ids:
                t = db.get(Turno, tid)
                if t:
                    db.delete(t)
            for oid in created_override_ids:
                o = db.get(AgendaExcepcionDia, oid)
                if o:
                    db.delete(o)
            # Clean up Saturday test schedule added for Dr. Gómez
            sat_rows = db.query(AgendaDisponibilidad).filter_by(
                id_profesional=MEDICO_GOMEZ_ID, dia_semana=5
            ).all()
            for row in sat_rows:
                db.delete(row)
            db.commit()


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_doctor_my_schedules_crud_overlap_replace_and_cross_doctor_isolation() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)

    gomez_hdr = {"Authorization": f"Bearer {_login(client, 'dr.gomez@turnosmed.local')}"}
    paz_hdr = {"Authorization": f"Bearer {_login(client, 'dra.paz@turnosmed.local')}"}

    created_schedule_ids: list[UUID] = []
    try:
        # 1. GET /my-schedules returns only Dr. Gómez's weekly windows
        r_list = client.get("/api/v1/scheduling/my-schedules", headers=gomez_hdr)
        assert r_list.status_code == 200
        initial_windows = r_list.json()
        assert len(initial_windows) >= 3
        assert all(w["id_profesional"] == str(MEDICO_GOMEZ_ID) for w in initial_windows)
        gomez_existing_id = initial_windows[0]["id_agenda"]

        # 2. POST /my-schedules creates a single Sunday window (201) and rejects overlapping duplicate (409)
        r_create = client.post(
            "/api/v1/scheduling/my-schedules",
            headers=gomez_hdr,
            json={
                "id_especialidad": str(ESP_CARDIO_ID),
                "dia_semana": 6,
                "hora_inicio": "10:00:00",
                "hora_fin": "12:00:00",
                "duracion_minutos": 30,
            },
        )
        assert r_create.status_code == 201, r_create.text
        sun_id = r_create.json()["id_agenda"]
        created_schedule_ids.append(UUID(sun_id))

        r_overlap = client.post(
            "/api/v1/scheduling/my-schedules",
            headers=gomez_hdr,
            json={
                "id_especialidad": str(ESP_CARDIO_ID),
                "dia_semana": 6,
                "hora_inicio": "11:00:00",
                "hora_fin": "13:00:00",
                "duracion_minutos": 30,
            },
        )
        assert r_overlap.status_code == 409

        # 3. PATCH /my-schedules/{id}: own succeeds (200), cross-doctor blocked (403)
        r_patch = client.patch(
            f"/api/v1/scheduling/my-schedules/{sun_id}",
            headers=gomez_hdr,
            json={"hora_fin": "12:30:00", "duracion_minutos": 20},
        )
        assert r_patch.status_code == 200
        assert r_patch.json()["duracion_minutos"] == 20

        assert (
            client.patch(
                f"/api/v1/scheduling/my-schedules/{gomez_existing_id}",
                headers=paz_hdr,
                json={"duracion_minutos": 15},
            ).status_code
            == 403
        )

        # 4. DELETE /my-schedules/{id}: cross-doctor blocked (403), own succeeds (204)
        assert (
            client.delete(
                f"/api/v1/scheduling/my-schedules/{gomez_existing_id}",
                headers=paz_hdr,
            ).status_code
            == 403
        )
        assert (
            client.delete(
                f"/api/v1/scheduling/my-schedules/{sun_id}",
                headers=gomez_hdr,
            ).status_code
            == 204
        )
        created_schedule_ids.clear()

        # 5. PUT /my-schedules/general with reemplazar_existentes=True replaces cleanly (then restore seed Mon/Wed/Fri)
        r_replace = client.put(
            "/api/v1/scheduling/my-schedules/general",
            headers=gomez_hdr,
            json={
                "id_especialidad": str(ESP_CARDIO_ID),
                "dias_semana": [0, 1],
                "hora_inicio": "08:00:00",
                "hora_fin": "10:00:00",
                "duracion_minutos": 20,
                "reemplazar_existentes": True,
            },
        )
        assert r_replace.status_code == 200
        assert sorted(w["dia_semana"] for w in r_replace.json()) == [0, 1]

        # Validation 422 on inverted general schedule time range
        assert (
            client.put(
                "/api/v1/scheduling/my-schedules/general",
                headers=gomez_hdr,
                json={
                    "id_especialidad": str(ESP_CARDIO_ID),
                    "dias_semana": [0],
                    "hora_inicio": "14:00:00",
                    "hora_fin": "12:00:00",
                    "duracion_minutos": 30,
                    "reemplazar_existentes": False,
                },
            ).status_code
            == 422
        )
    finally:
        # Restore Dr. Gómez's original seed schedule (Mon/Wed/Fri 09:00-13:00 30m)
        with SessionLocal() as db:
            for sid in created_schedule_ids:
                row = db.get(AgendaDisponibilidad, sid)
                if row:
                    db.delete(row)
            existing = db.query(AgendaDisponibilidad).filter_by(id_profesional=MEDICO_GOMEZ_ID).all()
            for row in existing:
                db.delete(row)
            db.commit()
            seed_database(db)
