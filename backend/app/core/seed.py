"""Idempotent database seed for TurnosMed (Phase 2).

Populates initial parameters, all internal user roles (ADMIN, MEDICO with license,
RECEPCIONISTA standard and ABAC-authorized HCE), specialties, weekly schedules,
patients, multi-state appointments, basal clinical profile, HCE evolutions/addenda,
and a sample WhatsApp Handoff ticket.

Usage inside container:
    python -m app.core.seed
"""

from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.domains.clinical_hce.models import (
    DocumentoAdjunto,
    HistoriaClinicaEntrada,
    PacienteAlergia,
    PacienteAntecedente,
    PacienteMedicacionHabitual,
)
from app.domains.scheduling_whatsapp.models import (
    AgendaDisponibilidad,
    BloqueoAgenda,
    Especialidad,
    Paciente,
    SesionWhatsAppHandoff,
    Turno,
)
from app.domains.security_admin.crypto import encrypt_totp_secret, generate_totp_secret, hash_password
from app.domains.security_admin.models import (
    AuditoriaAccesoHCE,
    ParametroYBackup,
    UsuarioInterno,
    UsuarioPasswordHistorial,
)

# Deterministic UUIDs so seed execution is 100% idempotent across runs and tests.
ADMIN_ID = UUID("10000000-0000-0000-0000-000000000001")
MEDICO_GOMEZ_ID = UUID("10000000-0000-0000-0000-000000000002")
MEDICO_PAZ_ID = UUID("10000000-0000-0000-0000-000000000003")
RECEPCION_ID = UUID("10000000-0000-0000-0000-000000000004")
RECEPCION_HCE_ID = UUID("10000000-0000-0000-0000-000000000005")

ESP_CARDIO_ID = UUID("20000000-0000-0000-0000-000000000001")
ESP_CLINICA_ID = UUID("20000000-0000-0000-0000-000000000002")
ESP_PEDIATRIA_ID = UUID("20000000-0000-0000-0000-000000000003")

PAC_DIAZ_ID = UUID("30000000-0000-0000-0000-000000000001")
PAC_LOPEZ_ID = UUID("30000000-0000-0000-0000-000000000002")
PAC_PEREZ_ID = UUID("30000000-0000-0000-0000-000000000003")
PAC_GOMEZ_ID = UUID("30000000-0000-0000-0000-000000000004")
PAC_SOSA_ID = UUID("30000000-0000-0000-0000-000000000005")

TURNO_FINALIZADO_ID = UUID("40000000-0000-0000-0000-000000000001")
TURNO_ATENCION_ID = UUID("40000000-0000-0000-0000-000000000002")
TURNO_SALA_ID = UUID("40000000-0000-0000-0000-000000000003")
TURNO_SOBRETURNO_ID = UUID("40000000-0000-0000-0000-000000000004")
TURNO_CONFIRMADO_ID = UUID("40000000-0000-0000-0000-000000000005")

ENTRADA_CERRADA_ID = UUID("50000000-0000-0000-0000-000000000001")
ENTRADA_ADENDA_ID = UUID("50000000-0000-0000-0000-000000000002")
ENTRADA_BORRADOR_ID = UUID("50000000-0000-0000-0000-000000000003")

DEFAULT_SEED_PASSWORD = "TurnosMed!2026"


def _seed_parameters(db: Session) -> None:
    existing = db.get(ParametroYBackup, 1)
    if existing is None:
        db.add(
            ParametroYBackup(
                id_parametro=1,
                horas_limite_cancelacion_bot=24,
                horas_recordatorio_wa=48,
                dias_vencimiento_password=90,
                timeout_inactividad_min=30,
                modo_whatsapp="HIBRIDO",
                motor_bot="REGLAS",
                backup_auto_activo=True,
                backup_frecuencia="DIARIA",
                backup_hora_ejecucion="02:00",
                backup_retencion_dias=30,
            )
        )


def _seed_users(db: Session) -> dict[str, int]:
    created = 0
    users_spec: list[dict[str, Any]] = [
        {
            "id_usuario": ADMIN_ID,
            "email": "admin@turnosmed.local",
            "nombre_completo": "Admin Sistema TurnosMed",
            "rol": "ADMIN",
            "numero_matricula": None,
            "permiso_hce_especial": False,
        },
        {
            "id_usuario": MEDICO_GOMEZ_ID,
            "email": "dr.gomez@turnosmed.local",
            "nombre_completo": "Dr. Martín Gómez",
            "rol": "MEDICO",
            "numero_matricula": "MN-114520",
            "permiso_hce_especial": False,
        },
        {
            "id_usuario": MEDICO_PAZ_ID,
            "email": "dra.paz@turnosmed.local",
            "nombre_completo": "Dra. Valeria Paz",
            "rol": "MEDICO",
            "numero_matricula": "MN-128904",
            "permiso_hce_especial": False,
        },
        {
            "id_usuario": RECEPCION_ID,
            "email": "recepcion@turnosmed.local",
            "nombre_completo": "Ana Gómez",
            "rol": "RECEPCIONISTA",
            "numero_matricula": None,
            "permiso_hce_especial": False,
        },
        {
            "id_usuario": RECEPCION_HCE_ID,
            "email": "recepcion.hce@turnosmed.local",
            "nombre_completo": "Lucas Medina",
            "rol": "RECEPCIONISTA",
            "numero_matricula": None,
            "permiso_hce_especial": True,
        },
    ]

    legacy_names = {
        "recepcion@turnosmed.local": "Ana Gómez (Recepción)",
        "recepcion.hce@turnosmed.local": "Lucas Medina (Autorizado HCE)",
    }

    for spec in users_spec:
        existing = db.scalar(select(UsuarioInterno).where(UsuarioInterno.email == spec["email"]))
        if existing is not None:
            if existing.nombre_completo == legacy_names.get(spec["email"]):
                existing.nombre_completo = spec["nombre_completo"]
                db.add(existing)
        if existing is None:
            pwd_hash = hash_password(DEFAULT_SEED_PASSWORD)
            user = UsuarioInterno(
                id_usuario=spec["id_usuario"],
                email=spec["email"],
                nombre_completo=spec["nombre_completo"],
                hash_password=pwd_hash,
                rol=spec["rol"],
                numero_matricula=spec["numero_matricula"],
                permiso_hce_especial=spec["permiso_hce_especial"],
                secret_2fa=encrypt_totp_secret(generate_totp_secret()),
                activo=True,
            )
            db.add(user)
            db.flush()
            db.add(UsuarioPasswordHistorial(id_usuario=user.id_usuario, hash_password=pwd_hash))
            created += 1
    return {"usuarios_creados": created}


def _seed_specialties_and_schedules(db: Session) -> dict[str, int]:
    created_esp = 0
    specialties = [
        (ESP_CARDIO_ID, "Cardiología", "Consultorio de cardiología clínica y electrocardiogramas"),
        (ESP_CLINICA_ID, "Clínica Médica", "Atención primaria y seguimiento clínico general"),
        (ESP_PEDIATRIA_ID, "Pediatría", "Control pediátrico y seguimiento infantil"),
    ]
    for esp_id, nombre, desc in specialties:
        if db.get(Especialidad, esp_id) is None:
            db.add(Especialidad(id_especialidad=esp_id, nombre=nombre, descripcion=desc, activa=True))
            created_esp += 1
    db.flush()

    created_agendas = 0
    # Mon-Fri schedules for both doctors
    agenda_defs = [
        (UUID("21000000-0000-0000-0000-000000000001"), MEDICO_GOMEZ_ID, ESP_CARDIO_ID, 0, time(9, 0), time(13, 0), 30),
        (UUID("21000000-0000-0000-0000-000000000002"), MEDICO_GOMEZ_ID, ESP_CARDIO_ID, 2, time(9, 0), time(13, 0), 30),
        (UUID("21000000-0000-0000-0000-000000000003"), MEDICO_GOMEZ_ID, ESP_CARDIO_ID, 4, time(9, 0), time(13, 0), 30),
        (UUID("21000000-0000-0000-0000-000000000004"), MEDICO_PAZ_ID, ESP_CLINICA_ID, 1, time(10, 0), time(14, 0), 20),
        (UUID("21000000-0000-0000-0000-000000000005"), MEDICO_PAZ_ID, ESP_CLINICA_ID, 3, time(10, 0), time(14, 0), 20),
    ]
    for ag_id, prof_id, esp_id, dia, h_ini, h_fin, dur in agenda_defs:
        if db.get(AgendaDisponibilidad, ag_id) is None:
            db.add(
                AgendaDisponibilidad(
                    id_agenda=ag_id,
                    id_profesional=prof_id,
                    id_especialidad=esp_id,
                    dia_semana=dia,
                    hora_inicio=h_ini,
                    hora_fin=h_fin,
                    duracion_minutos=dur,
                    activa=True,
                )
            )
            created_agendas += 1

    bloqueo_id = UUID("22000000-0000-0000-0000-000000000001")
    if db.get(BloqueoAgenda, bloqueo_id) is None:
        base_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=14)
        db.add(
            BloqueoAgenda(
                id_bloqueo=bloqueo_id,
                id_profesional=MEDICO_GOMEZ_ID,
                fecha_hora_inicio=base_day.replace(hour=9),
                fecha_hora_fin=base_day.replace(hour=13),
                motivo="Congreso Argentino de Cardiología",
                creado_por=RECEPCION_ID,
            )
        )

    return {"especialidades_creadas": created_esp, "agendas_creadas": created_agendas}


def _seed_patients(db: Session) -> dict[str, int]:
    created = 0
    patients_spec = [
        (PAC_DIAZ_ID, "22104551", "Roberto Díaz", "+5491155001101", "roberto.diaz@example.com", "OSDE 310", "6120049102"),
        (PAC_LOPEZ_ID, "28451990", "María López", "+5491155001102", "maria.lopez@example.com", "Swiss Medical", "8004512201"),
        (PAC_PEREZ_ID, "31882104", "Juan Pérez", "+5491155001103", "juan.perez@example.com", "IOMA", "1904481200"),
        (PAC_GOMEZ_ID, "29331002", "Elena Gómez", "+5491155001104", None, "Galeno Oro", "4451029911"),
        (PAC_SOSA_ID, "34519870", "Laura Sosa", "+5491155001105", "laura.sosa@example.com", "Medifé", "7712304510"),
    ]
    for pac_id, dni, nombre, tel, email, os_name, nro_af in patients_spec:
        if db.scalar(select(Paciente).where(Paciente.dni == dni)) is None:
            db.add(
                Paciente(
                    id_paciente=pac_id,
                    dni=dni,
                    nombre_completo=nombre,
                    telefono_whatsapp=tel,
                    email=email,
                    obra_social_prepaga=os_name,
                    nro_afiliado=nro_af,
                )
            )
            created += 1
    db.flush()
    return {"pacientes_creados": created}


def _seed_appointments_and_handoff(db: Session) -> dict[str, int]:
    created = 0
    today = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    base_930 = today.replace(hour=9, minute=30)

    appointments_spec = [
        (TURNO_FINALIZADO_ID, PAC_DIAZ_ID, MEDICO_GOMEZ_ID, ESP_CARDIO_ID, base_930, 30, False, "WEB", "FINALIZADO", base_930 - timedelta(minutes=10)),
        (TURNO_ATENCION_ID, PAC_LOPEZ_ID, MEDICO_GOMEZ_ID, ESP_CARDIO_ID, today.replace(hour=10, minute=0), 30, False, "WHATSAPP", "EN_ATENCION", today.replace(hour=9, minute=52)),
        (TURNO_SALA_ID, PAC_PEREZ_ID, MEDICO_GOMEZ_ID, ESP_CARDIO_ID, today.replace(hour=10, minute=30), 30, False, "WHATSAPP", "EN_SALA_DE_ESPERA", today.replace(hour=10, minute=15)),
        (TURNO_SOBRETURNO_ID, PAC_GOMEZ_ID, MEDICO_GOMEZ_ID, ESP_CARDIO_ID, today.replace(hour=10, minute=30), 30, True, "RECEPCION", "EN_SALA_DE_ESPERA", today.replace(hour=10, minute=22)),
        (TURNO_CONFIRMADO_ID, PAC_SOSA_ID, MEDICO_PAZ_ID, ESP_CLINICA_ID, today.replace(hour=11, minute=30), 20, False, "WEB", "CONFIRMADO", None),
    ]
    for t_id, pac_id, prof_id, esp_id, inicio, dur, sobre, canal, estado, llegada in appointments_spec:
        if db.get(Turno, t_id) is None:
            db.add(
                Turno(
                    id_turno=t_id,
                    id_paciente=pac_id,
                    id_profesional=prof_id,
                    id_especialidad=esp_id,
                    fecha_hora_inicio=inicio,
                    duracion_minutos=dur,
                    es_sobreturno=sobre,
                    canal_origen=canal,
                    estado=estado,
                    hora_llegada_sala=llegada,
                )
            )
            created += 1

    handoff_id = UUID("45000000-0000-0000-0000-000000000001")
    if db.get(SesionWhatsAppHandoff, handoff_id) is None:
        db.add(
            SesionWhatsAppHandoff(
                id_sesion=handoff_id,
                id_paciente=PAC_PEREZ_ID,
                telefono_whatsapp="+5491155001103",
                modo_actual="HANDOFF_RECEPCION",
                resumen_contexto={
                    "dni": "31882104",
                    "nombre": "Juan Pérez",
                    "motivo": "Solicitud de cancelación con menos de 24h de antelación (RN-06)",
                    "mensajes": ["Hola, necesito cancelar mi turno de hoy a las 10:30"],
                },
                estado_ticket="ABIERTO",
                es_alerta_cancelacion_tardia=True,
            )
        )
    db.flush()
    return {"turnos_creados": created}


def _seed_clinical_data(db: Session) -> dict[str, int]:
    created_entries = 0

    alergias = [
        (UUID("51000000-0000-0000-0000-000000000001"), PAC_LOPEZ_ID, "Penicilina", "MEDICAMENTO", "GRAVE_ANAFILAXIA", "Edema de glotis y broncoespasmo severo"),
        (UUID("51000000-0000-0000-0000-000000000002"), PAC_LOPEZ_ID, "Látex", "OTRO", "MODERADA", "Urticaria de contacto"),
        (UUID("51000000-0000-0000-0000-000000000003"), PAC_DIAZ_ID, "Ibuprofeno", "MEDICAMENTO", "LEVE", "Rash cutáneo leve"),
    ]
    for a_id, pac_id, alergeno, tipo, sev, reaccion in alergias:
        if db.get(PacienteAlergia, a_id) is None:
            db.add(
                PacienteAlergia(
                    id_alergia=a_id,
                    id_paciente=pac_id,
                    alergeno=alergeno,
                    tipo_alergia=tipo,
                    severidad=sev,
                    reaccion_observada=reaccion,
                    id_profesional_registra=MEDICO_GOMEZ_ID,
                    activo=True,
                )
            )

    ant_id = UUID("52000000-0000-0000-0000-000000000001")
    if db.get(PacienteAntecedente, ant_id) is None:
        db.add(
            PacienteAntecedente(
                id_antecedente=ant_id,
                id_paciente=PAC_LOPEZ_ID,
                categoria="MEDICO",
                descripcion="Hipertensión arterial esencial diagnosticada",
                fecha_aproximada="2018",
                observaciones="Control periódico semestral",
                id_profesional_registra=MEDICO_GOMEZ_ID,
                activo=True,
            )
        )

    med_id = UUID("53000000-0000-0000-0000-000000000001")
    if db.get(PacienteMedicacionHabitual, med_id) is None:
        db.add(
            PacienteMedicacionHabitual(
                id_medicacion=med_id,
                id_paciente=PAC_LOPEZ_ID,
                principio_activo_o_nombre="Enalapril 10 mg",
                dosis_frecuencia="1 comprimido cada 24 horas (mañana)",
                fecha_inicio=date(2020, 3, 15),
                id_profesional_registra=MEDICO_GOMEZ_ID,
                activo=True,
            )
        )

    if db.get(HistoriaClinicaEntrada, ENTRADA_CERRADA_ID) is None:
        db.add(
            HistoriaClinicaEntrada(
                id_entrada=ENTRADA_CERRADA_ID,
                id_paciente=PAC_DIAZ_ID,
                id_profesional=MEDICO_GOMEZ_ID,
                id_turno=TURNO_FINALIZADO_ID,
                estado_entrada="CERRADA_INMUTABLE",
                motivo_consulta="Control cardiológico anual",
                evolucion_texto="Paciente normotenso (TA 120/75 mmHg). ECG sin alteraciones agudas. Se indica continuar hábitos saludables.",
                matricula_profesional_firma="MN-114520",
            )
        )
        created_entries += 1

    db.flush()

    if db.get(HistoriaClinicaEntrada, ENTRADA_ADENDA_ID) is None:
        db.add(
            HistoriaClinicaEntrada(
                id_entrada=ENTRADA_ADENDA_ID,
                id_paciente=PAC_DIAZ_ID,
                id_profesional=MEDICO_GOMEZ_ID,
                id_turno=TURNO_FINALIZADO_ID,
                estado_entrada="CERRADA_INMUTABLE",
                motivo_consulta="Adenda: Aclaración de estudio complementario",
                evolucion_texto="Se adjunta solicitud de ecocardiograma Doppler color de control para próximo semestre.",
                matricula_profesional_firma="MN-114520",
                id_entrada_padre=ENTRADA_CERRADA_ID,
            )
        )
        created_entries += 1

    if db.get(HistoriaClinicaEntrada, ENTRADA_BORRADOR_ID) is None:
        db.add(
            HistoriaClinicaEntrada(
                id_entrada=ENTRADA_BORRADOR_ID,
                id_paciente=PAC_LOPEZ_ID,
                id_profesional=MEDICO_GOMEZ_ID,
                id_turno=TURNO_ATENCION_ID,
                estado_entrada="BORRADOR_PENDIENTE",
                motivo_consulta="Control de hipertensión arterial",
                evolucion_texto="Paciente refiere adherencia al tratamiento con Enalapril 10 mg/día. En curso de evaluación...",
                matricula_profesional_firma=None,
            )
        )
        created_entries += 1

    adjuntos = [
        (
            UUID("54000000-0000-0000-0000-000000000001"),
            PAC_DIAZ_ID,
            TURNO_FINALIZADO_ID,
            "ADMINISTRATIVO",
            "orden_cardiologia.pdf",
            "application/pdf",
            245760,
            "patients/22104551/admin/orden_cardiologia.pdf",
            "WEB",
        ),
        (
            UUID("54000000-0000-0000-0000-000000000002"),
            PAC_LOPEZ_ID,
            TURNO_ATENCION_ID,
            "CLINICO",
            "electrocardiograma_previo.pdf",
            "application/pdf",
            512000,
            "patients/28451990/clinical/electrocardiograma_previo.pdf",
            "MEDICO",
        ),
    ]
    for doc_id, pac_id, turno_id, cat, orig, mime, size, ruta, canal in adjuntos:
        if db.get(DocumentoAdjunto, doc_id) is None:
            db.add(
                DocumentoAdjunto(
                    id_documento=doc_id,
                    id_paciente=pac_id,
                    id_turno=turno_id,
                    categoria=cat,
                    nombre_archivo_original=orig,
                    mime_type=mime,
                    tamano_bytes=size,
                    ruta_storage_privado=ruta,
                    subido_por_canal=canal,
                )
            )

    audit_id = UUID("60000000-0000-0000-0000-000000000001")
    if db.get(AuditoriaAccesoHCE, audit_id) is None:
        db.add(
            AuditoriaAccesoHCE(
                id_auditoria=audit_id,
                id_usuario=MEDICO_GOMEZ_ID,
                id_paciente=PAC_DIAZ_ID,
                accion="CREAR_EVOLUCION",
                metadata_json={"source": "seed", "matricula": "MN-114520"},
            )
        )

    return {"entradas_hce_creadas": created_entries}


def seed_database(db: Session) -> dict[str, int]:
    """Run all idempotent seeders inside a single transaction."""
    summary: dict[str, int] = {}
    _seed_parameters(db)
    summary.update(_seed_users(db))
    summary.update(_seed_specialties_and_schedules(db))
    summary.update(_seed_patients(db))
    summary.update(_seed_appointments_and_handoff(db))
    summary.update(_seed_clinical_data(db))
    db.commit()
    return summary


def main() -> None:
    with SessionLocal() as db:
        result = seed_database(db)
        print(f"[TurnosMed Seed] Completado: {result}")


if __name__ == "__main__":
    main()
