from datetime import datetime, timedelta, timezone
import os
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core.database import Base, SessionLocal
from app.core.seed import (
    ESP_CARDIO_ID,
    MEDICO_GOMEZ_ID,
    PAC_DIAZ_ID,
    seed_database,
)
from app.domains.clinical_hce.models import HistoriaClinicaEntrada, PacienteAlergia
from app.domains.scheduling_whatsapp.models import Paciente, Turno
from app.domains.security_admin.models import UsuarioInterno

EXPECTED_TABLES = {
    "usuarios_internos",
    "usuarios_password_historial",
    "auditoria_accesos_hce",
    "parametros_y_backups",
    "historial_backups",
    "pacientes",
    "especialidades",
    "agendas_disponibilidad",
    "bloqueos_agenda",
    "turnos",
    "sesiones_whatsapp_handoff",
    "pacientes_alergias",
    "pacientes_antecedentes",
    "pacientes_medicacion_habitual",
    "historia_clinica_entradas",
    "documentos_adjuntos",
}


def _pg_tests_enabled() -> bool:
    return os.getenv("CI_VERIFY_POSTGRES") == "true" or os.getenv("RUN_PG_TESTS") == "true"


def test_all_phase2_entities_registered_in_metadata() -> None:
    registered = set(Base.metadata.tables.keys())
    missing = EXPECTED_TABLES - registered
    assert not missing, f"Missing SQLAlchemy tables in Base.metadata: {missing}"


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_seed_is_idempotent_and_populates_all_roles_and_entities() -> None:
    with SessionLocal() as db:
        seed_database(db)
        second_run = seed_database(db)
        assert second_run["usuarios_creados"] == 0
        assert second_run["pacientes_creados"] == 0
        assert second_run["turnos_creados"] == 0

        roles = set(db.scalars(select(UsuarioInterno.rol)).all())
        assert roles == {"ADMIN", "MEDICO", "RECEPCIONISTA"}

        authorized_hce = db.scalar(
            select(UsuarioInterno).where(UsuarioInterno.permiso_hce_especial.is_(True))
        )
        assert authorized_hce is not None
        assert db.query(Paciente).count() >= 5


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_rn07_medico_requires_unique_matricula() -> None:
    with SessionLocal() as db:
        # 1. MEDICO without matricula must fail CHECK constraint
        bad_doc = UsuarioInterno(
            email=f"nomat_{uuid4()}@turnosmed.local",
            nombre_completo="Dr. Sin Matricula",
            hash_password="hash",
            rol="MEDICO",
            numero_matricula=None,
        )
        db.add(bad_doc)
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

        # 2. Duplicate matricula must fail UNIQUE constraint
        dup_doc = UsuarioInterno(
            email=f"dup_{uuid4()}@turnosmed.local",
            nombre_completo="Dr. Duplicado",
            hash_password="hash",
            rol="MEDICO",
            numero_matricula="MN-114520",
        )
        db.add(dup_doc)
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_rn02_partial_unique_index_prevents_double_booking_but_allows_sobreturno_and_cancelled() -> None:
    slot = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(days=30)
    with SessionLocal() as db:
        seed_database(db)

        t1 = Turno(
            id_paciente=PAC_DIAZ_ID,
            id_profesional=MEDICO_GOMEZ_ID,
            id_especialidad=ESP_CARDIO_ID,
            fecha_hora_inicio=slot,
            duracion_minutos=30,
            es_sobreturno=False,
            canal_origen="WEB",
            estado="SOLICITADO",
        )
        db.add(t1)
        db.flush()

        # Concurrent normal booking on the exact same slot must fail (CA-01)
        t_collision = Turno(
            id_paciente=PAC_DIAZ_ID,
            id_profesional=MEDICO_GOMEZ_ID,
            id_especialidad=ESP_CARDIO_ID,
            fecha_hora_inicio=slot,
            duracion_minutos=30,
            es_sobreturno=False,
            canal_origen="WHATSAPP",
            estado="SOLICITADO",
        )
        db.add(t_collision)
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

        # Re-insert t1 as CANCELADO and verify a new booking on same slot succeeds, plus a sobreturno
        t_cancelled = Turno(
            id_paciente=PAC_DIAZ_ID,
            id_profesional=MEDICO_GOMEZ_ID,
            id_especialidad=ESP_CARDIO_ID,
            fecha_hora_inicio=slot,
            duracion_minutos=30,
            es_sobreturno=False,
            canal_origen="WEB",
            estado="CANCELADO",
        )
        t_new = Turno(
            id_paciente=PAC_DIAZ_ID,
            id_profesional=MEDICO_GOMEZ_ID,
            id_especialidad=ESP_CARDIO_ID,
            fecha_hora_inicio=slot,
            duracion_minutos=30,
            es_sobreturno=False,
            canal_origen="RECEPCION",
            estado="RESERVADO",
        )
        t_sobreturno = Turno(
            id_paciente=PAC_DIAZ_ID,
            id_profesional=MEDICO_GOMEZ_ID,
            id_especialidad=ESP_CARDIO_ID,
            fecha_hora_inicio=slot,
            duracion_minutos=30,
            es_sobreturno=True,
            canal_origen="RECEPCION",
            estado="RESERVADO",
        )
        db.add_all([t_cancelled, t_new, t_sobreturno])
        db.flush()
        db.rollback()


@pytest.mark.skipif(not _pg_tests_enabled(), reason="Runs against live PostgreSQL in CI or Docker")
def test_rn03_closed_hce_is_immutable_and_basal_forbids_physical_delete() -> None:
    with SessionLocal() as db:
        seed_database(db)

        # Closed HCE entry cannot be updated or deleted by PostgreSQL trigger
        with pytest.raises(DBAPIError, match="RN-03"):
            db.execute(
                text(
                    "UPDATE historia_clinica_entradas SET evolucion_texto = 'alterado' "
                    "WHERE estado_entrada = 'CERRADA_INMUTABLE'"
                )
            )
        db.rollback()

        with pytest.raises(DBAPIError, match="RN-03"):
            db.execute(
                text("DELETE FROM historia_clinica_entradas WHERE estado_entrada = 'CERRADA_INMUTABLE'")
            )
        db.rollback()

        # Draft entry CAN be updated
        draft = db.scalar(
            select(HistoriaClinicaEntrada).where(HistoriaClinicaEntrada.estado_entrada == "BORRADOR_PENDIENTE")
        )
        assert draft is not None
        draft.evolucion_texto = "Borrador actualizado en test"
        db.flush()
        db.rollback()

        # Physical DELETE on basal allergy is blocked; logical delete (activo=false) succeeds
        with pytest.raises(DBAPIError, match="borrado logico"):
            db.execute(text("DELETE FROM pacientes_alergias"))
        db.rollback()

        alergia = db.scalar(select(PacienteAlergia).where(PacienteAlergia.activo.is_(True)))
        assert alergia is not None
        alergia.activo = False
        db.flush()
        db.rollback()
