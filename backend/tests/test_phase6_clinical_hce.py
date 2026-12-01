from datetime import datetime, timedelta, timezone
import os
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest

from app.core.database import SessionLocal
from app.core.rate_limit import rate_limiter
from app.core.seed import (
    DEFAULT_SEED_PASSWORD,
    ESP_CARDIO_ID,
    MEDICO_GOMEZ_ID,
    PAC_LOPEZ_ID,
    seed_database,
)
from app.domains.clinical_hce.models import DocumentoAdjunto
from app.domains.clinical_hce.service import MAX_ATTACHMENT_BYTES, _validate_file_payload
from app.domains.scheduling_whatsapp.models import Paciente, Turno
from app.domains.security_admin.models import AuditoriaAccesoHCE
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


# --- Unit tests (no DB required) ---


def test_rn05_attachment_validation_mime_magic_bytes_and_size_limit() -> None:
    assert _validate_file_payload(b"%PDF-1.7\ncontent", "application/pdf") == "application/pdf"
    assert _validate_file_payload(b"\x89PNG\r\n\x1a\nrest", "image/png") == "image/png"
    assert _validate_file_payload(b"\xff\xd8\xff\xe0rest", "image/jpeg") == "image/jpeg"

    # Unsupported MIME -> 415
    with pytest.raises(HTTPException) as exc_mime:
        _validate_file_payload(b"hello", "text/plain")
    assert exc_mime.value.status_code == 415

    # Spoofed PDF magic bytes -> 400
    with pytest.raises(HTTPException) as exc_magic:
        _validate_file_payload(b"NOT_A_PDF", "application/pdf")
    assert exc_magic.value.status_code == 400

    # Empty file -> 400
    with pytest.raises(HTTPException) as exc_empty:
        _validate_file_payload(b"", "application/pdf")
    assert exc_empty.value.status_code == 400

    # > 10 MB -> 413
    oversized = b"%PDF-1.7" + (b"0" * MAX_ATTACHMENT_BYTES)
    with pytest.raises(HTTPException) as exc_size:
        _validate_file_payload(oversized, "application/pdf")
    assert exc_size.value.status_code == 413


# --- PostgreSQL Integration Tests (RF-06, RF-07, RN-03, RN-05, RN-08, CA-04, H-01) ---


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_hce_rbac_abac_basal_profile_and_logical_deactivation() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)

    admin_hdr = {"Authorization": f"Bearer {_login_full(client, 'admin@turnosmed.local')}"}
    recep_hdr = {"Authorization": f"Bearer {_login_full(client, 'recepcion@turnosmed.local')}"}
    recep_hce_hdr = {"Authorization": f"Bearer {_login_full(client, 'recepcion.hce@turnosmed.local')}"}
    medico_hdr = {"Authorization": f"Bearer {_login_full(client, 'dr.gomez@turnosmed.local')}"}

    # 1. Read HCE segregation: ADMIN=403, RECEP=403, RECEP_HCE=200 (solo_lectura=True), MEDICO=200 (solo_lectura=False)
    assert client.get(f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/hce", headers=admin_hdr).status_code == 403
    assert client.get(f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/hce", headers=recep_hdr).status_code == 403

    ro_resp = client.get(f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/hce", headers=recep_hce_hdr)
    assert ro_resp.status_code == 200, ro_resp.text
    ro_body = ro_resp.json()
    assert ro_body["solo_lectura"] is True
    assert ro_body["tiene_alergia_grave"] is True
    assert ro_body["banner_alergias"][0]["severidad"] == "GRAVE_ANAFILAXIA"

    # Authorized HCE personnel CANNOT write basal profile items
    assert (
        client.post(
            f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/allergies",
            headers=recep_hce_hdr,
            json={"alergeno": "Polen", "tipo_alergia": "AMBIENTAL", "severidad": "LEVE"},
        ).status_code
        == 403
    )

    # 2. MEDICO writes allergy, antecedent, and medication, then logically deactivates each (never physical DELETE)
    med_hce = client.get(f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/hce", headers=medico_hdr)
    assert med_hce.status_code == 200
    assert med_hce.json()["solo_lectura"] is False

    a_resp = client.post(
        f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/allergies",
        headers=medico_hdr,
        json={"alergeno": f"Yodo-{uuid4().hex[:4]}", "tipo_alergia": "MEDICAMENTO", "severidad": "MODERADA"},
    )
    assert a_resp.status_code == 201, a_resp.text
    alergia_id = a_resp.json()["id_alergia"]

    deact_a = client.post(f"/api/v1/clinical/allergies/{alergia_id}/deactivate", headers=medico_hdr)
    assert deact_a.status_code == 200
    assert deact_a.json()["activo"] is False
    assert deact_a.json()["id_profesional_desactiva"] == str(MEDICO_GOMEZ_ID)
    assert deact_a.json()["fecha_desactivacion"] is not None

    ant_resp = client.post(
        f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/antecedents",
        headers=medico_hdr,
        json={"categoria": "QUIRURGICO", "descripcion": "Apendicectomía", "fecha_aproximada": "2012"},
    )
    assert ant_resp.status_code == 201
    deact_ant = client.post(
        f"/api/v1/clinical/antecedents/{ant_resp.json()['id_antecedente']}/deactivate",
        headers=medico_hdr,
    )
    assert deact_ant.status_code == 200
    assert deact_ant.json()["activo"] is False

    med_resp = client.post(
        f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/medications",
        headers=medico_hdr,
        json={"principio_activo_o_nombre": "Atorvastatina 20 mg", "dosis_frecuencia": "1 comprimido por noche"},
    )
    assert med_resp.status_code == 201
    deact_med = client.post(
        f"/api/v1/clinical/medications/{med_resp.json()['id_medicacion']}/deactivate",
        headers=medico_hdr,
    )
    assert deact_med.status_code == 200
    assert deact_med.json()["activo"] is False

    # Verify audit event LEER_HCE was recorded
    with SessionLocal() as db:
        assert db.query(AuditoriaAccesoHCE).filter_by(accion="LEER_HCE", id_paciente=PAC_LOPEZ_ID).count() >= 2


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_ca04_autosave_timeout_h01_rn03_immutable_close_and_addenda() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)

    medico_token = _login_full(client, "dr.gomez@turnosmed.local")
    medico_hdr = {"Authorization": f"Bearer {medico_token}"}

    # Create a dedicated in-care appointment to verify auto-finalization on close
    turno_id = uuid4()
    with SessionLocal() as db:
        db.add(
            Turno(
                id_turno=turno_id,
                id_paciente=PAC_LOPEZ_ID,
                id_profesional=MEDICO_GOMEZ_ID,
                id_especialidad=ESP_CARDIO_ID,
                fecha_hora_inicio=datetime.now(timezone.utc) + timedelta(days=50, hours=uuid4().int % 10),
                duracion_minutos=30,
                es_sobreturno=True,
                canal_origen="RECEPCION",
                estado="EN_ATENCION",
            )
        )
        db.commit()

    # 1. CA-04 / H-01: Autosave unsaved evolution as BORRADOR_PENDIENTE and close session
    auto_resp = client.post(
        f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/evolutions/autosave-timeout",
        headers=medico_hdr,
        json={
            "id_turno": str(turno_id),
            "motivo_consulta": "Control post-esfuerzo (CA-04)",
            "evolucion_texto": "Texto extenso redactado antes de expirar sesión de 30 minutos.",
            "cerrar_sesion": True,
        },
    )
    assert auto_resp.status_code == 200, auto_resp.text
    auto_body = auto_resp.json()
    assert auto_body["sesion_cerrada"] is True
    assert auto_body["entrada"]["estado_entrada"] == "BORRADOR_PENDIENTE"
    draft_id = auto_body["entrada"]["id_entrada"]

    # Previous session token is now invalid (401)
    assert client.get("/api/v1/auth/me", headers=medico_hdr).status_code == 401

    # 2. Same-day relogin skips 2FA and physician recovers the draft
    relogin = client.post(
        "/api/v1/auth/login",
        json={"email": "dr.gomez@turnosmed.local", "password": DEFAULT_SEED_PASSWORD},
    )
    assert relogin.status_code == 200
    assert relogin.json()["status"] == "AUTHENTICATED"
    new_hdr = {"Authorization": f"Bearer {relogin.json()['access_token']}"}

    hce_after = client.get(f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/hce", headers=new_hdr)
    assert hce_after.status_code == 200
    assert any(d["id_entrada"] == draft_id for d in hce_after.json()["borradores_pendientes"])

    # 3. Update draft while still BORRADOR_PENDIENTE, then close permanently (RN-03)
    upd = client.put(
        f"/api/v1/clinical/evolutions/{draft_id}",
        headers=new_hdr,
        json={"evolucion_texto": "Texto completado tras reingreso del mismo día."},
    )
    assert upd.status_code == 200

    closed = client.post(f"/api/v1/clinical/evolutions/{draft_id}/close", headers=new_hdr)
    assert closed.status_code == 200, closed.text
    assert closed.json()["estado_entrada"] == "CERRADA_INMUTABLE"
    assert closed.json()["matricula_profesional_firma"] == "MN-114520"

    # Linked EN_ATENCION appointment automatically moved to FINALIZADO
    with SessionLocal() as db:
        t = db.get(Turno, turno_id)
        assert t is not None and t.estado == "FINALIZADO"

    # 4. RN-03: Attempting to edit closed evolution fails with 409 Conflict
    edit_closed = client.put(
        f"/api/v1/clinical/evolutions/{draft_id}",
        headers=new_hdr,
        json={"evolucion_texto": "Intento de alterar evolución cerrada"},
    )
    assert edit_closed.status_code == 409

    # 5. RN-03: Create Addendum linked to closed evolution
    addenda = client.post(
        f"/api/v1/clinical/evolutions/{draft_id}/addenda",
        headers=new_hdr,
        json={"motivo_consulta": "Adenda aclaratoria", "evolucion_texto": "Se agrega indicación de laboratorio."},
    )
    assert addenda.status_code == 201, addenda.text
    assert addenda.json()["id_entrada_padre"] == draft_id
    assert addenda.json()["estado_entrada"] == "CERRADA_INMUTABLE"
    assert addenda.json()["matricula_profesional_firma"] == "MN-114520"

    hce_final = client.get(f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/hce", headers=new_hdr).json()
    parent_ev = next(e for e in hce_final["evoluciones"] if e["id_entrada"] == draft_id)
    assert len(parent_ev["adendas"]) == 1
    assert parent_ev["adendas"][0]["id_entrada"] == addenda.json()["id_entrada"]


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_rf07_rn05_segregated_attachments_and_signed_urls() -> None:
    with SessionLocal() as db:
        seed_database(db)

    app = create_app()
    client = TestClient(app)

    admin_hdr = {"Authorization": f"Bearer {_login_full(client, 'admin@turnosmed.local')}"}
    recep_hdr = {"Authorization": f"Bearer {_login_full(client, 'recepcion@turnosmed.local')}"}
    recep_hce_hdr = {"Authorization": f"Bearer {_login_full(client, 'recepcion.hce@turnosmed.local')}"}
    medico_hdr = {"Authorization": f"Bearer {_login_full(client, 'dr.gomez@turnosmed.local')}"}

    created_doc_ids: list[UUID] = []
    created_turno_id = uuid4()

    with SessionLocal() as db:
        pac = db.get(Paciente, PAC_LOPEZ_ID)
        assert pac is not None
        pac_dni = pac.dni
        db.add(
            Turno(
                id_turno=created_turno_id,
                id_paciente=PAC_LOPEZ_ID,
                id_profesional=MEDICO_GOMEZ_ID,
                id_especialidad=ESP_CARDIO_ID,
                fecha_hora_inicio=datetime.now(timezone.utc) + timedelta(days=55, hours=uuid4().int % 10),
                duracion_minutos=30,
                es_sobreturno=True,
                canal_origen="WEB",
                estado="RESERVADO",
            )
        )
        db.commit()

    try:
        with patch("app.domains.clinical_hce.service.upload_private_object") as mock_upload:
            # 1. Public optional upload during Web booking (ADMINISTRATIVO)
            pub_admin = client.post(
                f"/api/v1/public/appointments/{created_turno_id}/attachments",
                data={"dni": pac_dni, "categoria": "ADMINISTRATIVO", "canal": "WEB"},
                files={"file": ("carnet_os.jpg", b"\xff\xd8\xff\xe0fakejpeg", "image/jpeg")},
            )
            assert pub_admin.status_code == 201, pub_admin.text
            admin_doc_id = UUID(pub_admin.json()["id_documento"])
            created_doc_ids.append(admin_doc_id)

            # 2. Reception CANNOT upload CLINICO directly (RN-05)
            bad_recep_clin = client.post(
                f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/attachments",
                headers=recep_hdr,
                data={"categoria": "CLINICO"},
                files={"file": ("estudio.pdf", b"%PDF-1.7\nbody", "application/pdf")},
            )
            assert bad_recep_clin.status_code == 403

            # 3. MEDICO uploads CLINICO study PDF
            med_clin = client.post(
                f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/attachments",
                headers=medico_hdr,
                data={"categoria": "CLINICO", "id_turno": str(created_turno_id)},
                files={"file": ("ecg_control.pdf", b"%PDF-1.7\necgdata", "application/pdf")},
            )
            assert med_clin.status_code == 201, med_clin.text
            clin_doc_id = UUID(med_clin.json()["id_documento"])
            created_doc_ids.append(clin_doc_id)
            assert mock_upload.call_count == 2

        # 4. RN-05 Segregation on listing & 5-minute Signed URLs
        assert client.get(f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/attachments", headers=admin_hdr).status_code == 403

        # Standard Reception sees ADMINISTRATIVO, gets 403 on CLINICO list & download
        r_list = client.get(f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/attachments", headers=recep_hdr)
        assert r_list.status_code == 200
        assert all(d["categoria"] == "ADMINISTRATIVO" for d in r_list.json())
        assert (
            client.get(
                f"/api/v1/clinical/patients/{PAC_LOPEZ_ID}/attachments?categoria=CLINICO",
                headers=recep_hdr,
            ).status_code
            == 403
        )
        assert client.get(f"/api/v1/clinical/attachments/{clin_doc_id}/download-url", headers=recep_hdr).status_code == 403

        # Standard Reception CAN download ADMINISTRATIVO via 5-minute Signed URL
        admin_dl = client.get(f"/api/v1/clinical/attachments/{admin_doc_id}/download-url", headers=recep_hdr)
        assert admin_dl.status_code == 200
        assert admin_dl.json()["expires_in_seconds"] == 300
        assert "X-Amz-Signature=" in admin_dl.json()["signed_url"]

        # Authorized HCE & MEDICO CAN download CLINICO via 5-minute Signed URL (audited)
        for hdr in (recep_hce_hdr, medico_hdr):
            clin_dl = client.get(f"/api/v1/clinical/attachments/{clin_doc_id}/download-url", headers=hdr)
            assert clin_dl.status_code == 200
            assert clin_dl.json()["expires_in_seconds"] == 300
            assert "X-Amz-Signature=" in clin_dl.json()["signed_url"]

        with SessionLocal() as db:
            assert (
                db.query(AuditoriaAccesoHCE)
                .filter_by(accion="DESCARGAR_ADJUNTO_CLINICO", id_paciente=PAC_LOPEZ_ID)
                .count()
                >= 2
            )
    finally:
        with SessionLocal() as db:
            for d_id in created_doc_ids:
                d = db.get(DocumentoAdjunto, d_id)
                if d:
                    db.delete(d)
            t = db.get(Turno, created_turno_id)
            if t:
                db.delete(t)
            db.commit()
