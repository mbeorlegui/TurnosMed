"""phase2_initial_schema

Revision ID: 20261130_0001
Revises:
Create Date: 2026-11-30 15:55:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261130_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- 1. security_admin ---
    op.create_table(
        "usuarios_internos",
        sa.Column("id_usuario", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("nombre_completo", sa.String(length=200), nullable=False),
        sa.Column("hash_password", sa.String(length=255), nullable=False),
        sa.Column("rol", sa.String(length=20), nullable=False),
        sa.Column("numero_matricula", sa.String(length=64), nullable=True),
        sa.Column("permiso_hce_especial", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("secret_2fa", sa.Text(), nullable=True),
        sa.Column("fecha_ultimo_cambio_pwd", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("fecha_ultimo_2fa_exitoso", sa.Date(), nullable=True),
        sa.Column("ultima_actividad", sa.DateTime(timezone=True), nullable=True),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_usuario", name=op.f("pk_usuarios_internos")),
        sa.UniqueConstraint("email", name=op.f("uq_usuarios_internos_email")),
        sa.UniqueConstraint("numero_matricula", name=op.f("uq_usuarios_internos_numero_matricula")),
        sa.CheckConstraint("rol IN ('ADMIN', 'MEDICO', 'RECEPCIONISTA')", name=op.f("ck_usuarios_internos_rol_valido")),
        sa.CheckConstraint(
            "rol != 'MEDICO' OR numero_matricula IS NOT NULL",
            name=op.f("ck_usuarios_internos_rn07_matricula_obligatoria"),
        ),
    )
    op.create_index(op.f("ix_usuarios_internos_email"), "usuarios_internos", ["email"], unique=True)
    op.create_index(op.f("ix_usuarios_internos_rol"), "usuarios_internos", ["rol"], unique=False)

    op.create_table(
        "usuarios_password_historial",
        sa.Column("id_historial", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_usuario", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("hash_password", sa.String(length=255), nullable=False),
        sa.Column("fecha_registro", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_historial", name=op.f("pk_usuarios_password_historial")),
        sa.ForeignKeyConstraint(
            ["id_usuario"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_usuarios_password_historial_id_usuario_usuarios_internos"),
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        op.f("ix_usuarios_password_historial_id_usuario"),
        "usuarios_password_historial",
        ["id_usuario"],
        unique=False,
    )

    op.create_table(
        "auditoria_accesos_hce",
        sa.Column("id_auditoria", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_usuario", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("fecha_hora", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("id_paciente", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("accion", sa.String(length=80), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.PrimaryKeyConstraint("id_auditoria", name=op.f("pk_auditoria_accesos_hce")),
        sa.ForeignKeyConstraint(
            ["id_usuario"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_auditoria_accesos_hce_id_usuario_usuarios_internos"),
            ondelete="SET NULL",
        ),
    )
    op.create_index(op.f("ix_auditoria_accesos_hce_accion"), "auditoria_accesos_hce", ["accion"], unique=False)
    op.create_index(op.f("ix_auditoria_accesos_hce_fecha_hora"), "auditoria_accesos_hce", ["fecha_hora"], unique=False)
    op.create_index(op.f("ix_auditoria_accesos_hce_id_paciente"), "auditoria_accesos_hce", ["id_paciente"], unique=False)
    op.create_index(op.f("ix_auditoria_accesos_hce_id_usuario"), "auditoria_accesos_hce", ["id_usuario"], unique=False)

    op.create_table(
        "parametros_y_backups",
        sa.Column("id_parametro", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("horas_limite_cancelacion_bot", sa.Integer(), nullable=False, server_default=sa.text("24")),
        sa.Column("horas_recordatorio_wa", sa.Integer(), nullable=False, server_default=sa.text("48")),
        sa.Column("dias_vencimiento_password", sa.Integer(), nullable=False, server_default=sa.text("90")),
        sa.Column("timeout_inactividad_min", sa.Integer(), nullable=False, server_default=sa.text("30")),
        sa.Column("modo_whatsapp", sa.String(length=20), nullable=False, server_default=sa.text("'HIBRIDO'")),
        sa.Column("motor_bot", sa.String(length=20), nullable=False, server_default=sa.text("'REGLAS'")),
        sa.Column("backup_auto_activo", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("backup_frecuencia", sa.String(length=20), nullable=False, server_default=sa.text("'DIARIA'")),
        sa.Column("backup_hora_ejecucion", sa.String(length=5), nullable=False, server_default=sa.text("'02:00'")),
        sa.Column("backup_retencion_dias", sa.Integer(), nullable=False, server_default=sa.text("30")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_parametro", name=op.f("pk_parametros_y_backups")),
        sa.CheckConstraint("id_parametro = 1", name=op.f("ck_parametros_y_backups_singleton_parametros")),
        sa.CheckConstraint("horas_limite_cancelacion_bot >= 0", name=op.f("ck_parametros_y_backups_horas_cancelacion_no_negativa")),
        sa.CheckConstraint("horas_recordatorio_wa >= 1", name=op.f("ck_parametros_y_backups_horas_recordatorio_positiva")),
        sa.CheckConstraint("dias_vencimiento_password >= 1", name=op.f("ck_parametros_y_backups_dias_vencimiento_positivo")),
        sa.CheckConstraint("timeout_inactividad_min >= 5", name=op.f("ck_parametros_y_backups_timeout_inactividad_minimo")),
        sa.CheckConstraint("modo_whatsapp IN ('AUTOGESTION', 'HIBRIDO', 'RECEPCION')", name=op.f("ck_parametros_y_backups_modo_whatsapp_valido")),
        sa.CheckConstraint("motor_bot IN ('REGLAS', 'LLM')", name=op.f("ck_parametros_y_backups_motor_bot_valido")),
        sa.CheckConstraint("backup_frecuencia IN ('DIARIA', 'SEMANAL')", name=op.f("ck_parametros_y_backups_backup_frecuencia_valida")),
    )

    op.create_table(
        "historial_backups",
        sa.Column("id_backup", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("fecha_hora", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("ruta_boveda", sa.String(length=500), nullable=False),
        sa.Column("hash_hmac", sa.String(length=128), nullable=False),
        sa.Column("tamano_bytes", sa.BigInteger(), nullable=False),
        sa.Column("estado", sa.String(length=30), nullable=False),
        sa.Column("ejecutado_por", postgresql.UUID(as_uuid=True), nullable=True),
        sa.PrimaryKeyConstraint("id_backup", name=op.f("pk_historial_backups")),
        sa.ForeignKeyConstraint(
            ["ejecutado_por"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_historial_backups_ejecutado_por_usuarios_internos"),
            ondelete="SET NULL",
        ),
        sa.CheckConstraint("tipo IN ('AUTOMATICO', 'MANUAL')", name=op.f("ck_historial_backups_backup_tipo_valido")),
        sa.CheckConstraint("estado IN ('COMPLETADO', 'FALLIDO', 'RESTAURADO')", name=op.f("ck_historial_backups_backup_estado_valido")),
    )
    op.create_index(op.f("ix_historial_backups_fecha_hora"), "historial_backups", ["fecha_hora"], unique=False)

    # --- 2. scheduling_whatsapp ---
    op.create_table(
        "pacientes",
        sa.Column("id_paciente", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dni", sa.String(length=20), nullable=False),
        sa.Column("nombre_completo", sa.String(length=200), nullable=False),
        sa.Column("telefono_whatsapp", sa.String(length=40), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("obra_social_prepaga", sa.String(length=120), nullable=True),
        sa.Column("nro_afiliado", sa.String(length=80), nullable=True),
        sa.Column("fecha_alta", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_paciente", name=op.f("pk_pacientes")),
        sa.UniqueConstraint("dni", name=op.f("uq_pacientes_dni")),
    )
    op.create_index(op.f("ix_pacientes_dni"), "pacientes", ["dni"], unique=True)
    op.create_index(op.f("ix_pacientes_telefono_whatsapp"), "pacientes", ["telefono_whatsapp"], unique=False)

    op.create_table(
        "especialidades",
        sa.Column("id_especialidad", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("descripcion", sa.String(length=300), nullable=True),
        sa.Column("activa", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.PrimaryKeyConstraint("id_especialidad", name=op.f("pk_especialidades")),
        sa.UniqueConstraint("nombre", name=op.f("uq_especialidades_nombre")),
    )

    op.create_table(
        "agendas_disponibilidad",
        sa.Column("id_agenda", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_profesional", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_especialidad", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dia_semana", sa.Integer(), nullable=False),
        sa.Column("hora_inicio", sa.Time(), nullable=False),
        sa.Column("hora_fin", sa.Time(), nullable=False),
        sa.Column("duracion_minutos", sa.Integer(), nullable=False, server_default=sa.text("30")),
        sa.Column("activa", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_agenda", name=op.f("pk_agendas_disponibilidad")),
        sa.ForeignKeyConstraint(
            ["id_profesional"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_agendas_disponibilidad_id_profesional_usuarios_internos"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_especialidad"],
            ["especialidades.id_especialidad"],
            name=op.f("fk_agendas_disponibilidad_id_especialidad_especialidades"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("dia_semana BETWEEN 0 AND 6", name=op.f("ck_agendas_disponibilidad_dia_semana_valido")),
        sa.CheckConstraint("duracion_minutos > 0", name=op.f("ck_agendas_disponibilidad_duracion_positiva")),
        sa.CheckConstraint("hora_fin > hora_inicio", name=op.f("ck_agendas_disponibilidad_rango_horario_valido")),
    )
    op.create_index(op.f("ix_agendas_disponibilidad_id_especialidad"), "agendas_disponibilidad", ["id_especialidad"], unique=False)
    op.create_index(op.f("ix_agendas_disponibilidad_id_profesional"), "agendas_disponibilidad", ["id_profesional"], unique=False)

    op.create_table(
        "bloqueos_agenda",
        sa.Column("id_bloqueo", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_profesional", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("fecha_hora_inicio", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fecha_hora_fin", sa.DateTime(timezone=True), nullable=False),
        sa.Column("motivo", sa.String(length=255), nullable=False),
        sa.Column("creado_por", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_bloqueo", name=op.f("pk_bloqueos_agenda")),
        sa.ForeignKeyConstraint(
            ["id_profesional"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_bloqueos_agenda_id_profesional_usuarios_internos"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["creado_por"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_bloqueos_agenda_creado_por_usuarios_internos"),
            ondelete="SET NULL",
        ),
        sa.CheckConstraint("fecha_hora_fin > fecha_hora_inicio", name=op.f("ck_bloqueos_agenda_rango_bloqueo_valido")),
    )
    op.create_index(op.f("ix_bloqueos_agenda_id_profesional"), "bloqueos_agenda", ["id_profesional"], unique=False)

    op.create_table(
        "turnos",
        sa.Column("id_turno", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_paciente", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_profesional", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_especialidad", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("fecha_hora_inicio", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duracion_minutos", sa.Integer(), nullable=False, server_default=sa.text("30")),
        sa.Column("es_sobreturno", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("canal_origen", sa.String(length=20), nullable=False),
        sa.Column("estado", sa.String(length=30), nullable=False, server_default=sa.text("'SOLICITADO'")),
        sa.Column("hora_llegada_sala", sa.DateTime(timezone=True), nullable=True),
        sa.Column("bloqueo_expira_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("observaciones", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_turno", name=op.f("pk_turnos")),
        sa.ForeignKeyConstraint(
            ["id_paciente"],
            ["pacientes.id_paciente"],
            name=op.f("fk_turnos_id_paciente_pacientes"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_profesional"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_turnos_id_profesional_usuarios_internos"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_especialidad"],
            ["especialidades.id_especialidad"],
            name=op.f("fk_turnos_id_especialidad_especialidades"),
            ondelete="SET NULL",
        ),
        sa.CheckConstraint("canal_origen IN ('RECEPCION', 'WEB', 'WHATSAPP')", name=op.f("ck_turnos_canal_origen_valido")),
        sa.CheckConstraint(
            "estado IN ('SOLICITADO', 'RESERVADO', 'CONFIRMADO', 'EN_SALA_DE_ESPERA', "
            "'EN_ATENCION', 'FINALIZADO', 'CANCELADO', 'REPROGRAMACION_PENDIENTE', 'AUSENTE')",
            name=op.f("ck_turnos_estado_turno_valido"),
        ),
        sa.CheckConstraint("duracion_minutos > 0", name=op.f("ck_turnos_turno_duracion_positiva")),
    )
    op.create_index(op.f("ix_turnos_estado"), "turnos", ["estado"], unique=False)
    op.create_index(op.f("ix_turnos_fecha_hora_inicio"), "turnos", ["fecha_hora_inicio"], unique=False)
    op.create_index(op.f("ix_turnos_id_paciente"), "turnos", ["id_paciente"], unique=False)
    op.create_index(op.f("ix_turnos_id_profesional"), "turnos", ["id_profesional"], unique=False)
    op.create_index(
        "uq_turnos_slot_activo",
        "turnos",
        ["id_profesional", "fecha_hora_inicio"],
        unique=True,
        postgresql_where=sa.text("es_sobreturno = false AND estado NOT IN ('CANCELADO', 'REPROGRAMACION_PENDIENTE')"),
    )

    op.create_table(
        "sesiones_whatsapp_handoff",
        sa.Column("id_sesion", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_paciente", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("telefono_whatsapp", sa.String(length=40), nullable=False),
        sa.Column("modo_actual", sa.String(length=30), nullable=False, server_default=sa.text("'BOT_REGLAS'")),
        sa.Column("resumen_contexto", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("estado_ticket", sa.String(length=30), nullable=False, server_default=sa.text("'ABIERTO'")),
        sa.Column("es_alerta_cancelacion_tardia", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("id_recepcionista_asignado", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_sesion", name=op.f("pk_sesiones_whatsapp_handoff")),
        sa.ForeignKeyConstraint(
            ["id_paciente"],
            ["pacientes.id_paciente"],
            name=op.f("fk_sesiones_whatsapp_handoff_id_paciente_pacientes"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["id_recepcionista_asignado"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_sesiones_whatsapp_handoff_id_recepcionista_asignado_usuarios_internos"),
            ondelete="SET NULL",
        ),
        sa.CheckConstraint("modo_actual IN ('BOT_REGLAS', 'BOT_LLM', 'HANDOFF_RECEPCION')", name=op.f("ck_sesiones_whatsapp_handoff_modo_actual_valido")),
        sa.CheckConstraint("estado_ticket IN ('ABIERTO', 'EN_ATENCION', 'RESUELTO', 'EXPIRADO')", name=op.f("ck_sesiones_whatsapp_handoff_estado_ticket_valido")),
    )
    op.create_index(op.f("ix_sesiones_whatsapp_handoff_estado_ticket"), "sesiones_whatsapp_handoff", ["estado_ticket"], unique=False)
    op.create_index(op.f("ix_sesiones_whatsapp_handoff_id_paciente"), "sesiones_whatsapp_handoff", ["id_paciente"], unique=False)
    op.create_index(op.f("ix_sesiones_whatsapp_handoff_telefono_whatsapp"), "sesiones_whatsapp_handoff", ["telefono_whatsapp"], unique=False)

    # --- 3. clinical_hce ---
    op.create_table(
        "pacientes_alergias",
        sa.Column("id_alergia", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_paciente", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("alergeno", sa.String(length=200), nullable=False),
        sa.Column("tipo_alergia", sa.String(length=30), nullable=False),
        sa.Column("severidad", sa.String(length=30), nullable=False),
        sa.Column("reaccion_observada", sa.Text(), nullable=True),
        sa.Column("fecha_registro", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("id_profesional_registra", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("id_profesional_desactiva", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("fecha_desactivacion", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_alergia", name=op.f("pk_pacientes_alergias")),
        sa.ForeignKeyConstraint(
            ["id_paciente"],
            ["pacientes.id_paciente"],
            name=op.f("fk_pacientes_alergias_id_paciente_pacientes"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_profesional_registra"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_pacientes_alergias_id_profesional_registra_usuarios_internos"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_profesional_desactiva"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_pacientes_alergias_id_profesional_desactiva_usuarios_internos"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("tipo_alergia IN ('MEDICAMENTO', 'ALIMENTO', 'AMBIENTAL', 'OTRO')", name=op.f("ck_pacientes_alergias_tipo_alergia_valido")),
        sa.CheckConstraint("severidad IN ('LEVE', 'MODERADA', 'GRAVE_ANAFILAXIA')", name=op.f("ck_pacientes_alergias_severidad_alergia_valida")),
    )
    op.create_index(op.f("ix_pacientes_alergias_id_paciente"), "pacientes_alergias", ["id_paciente"], unique=False)

    op.create_table(
        "pacientes_antecedentes",
        sa.Column("id_antecedente", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_paciente", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("categoria", sa.String(length=30), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=False),
        sa.Column("fecha_aproximada", sa.String(length=50), nullable=True),
        sa.Column("observaciones", sa.Text(), nullable=True),
        sa.Column("fecha_registro", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("id_profesional_registra", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("id_profesional_desactiva", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("fecha_desactivacion", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_antecedente", name=op.f("pk_pacientes_antecedentes")),
        sa.ForeignKeyConstraint(
            ["id_paciente"],
            ["pacientes.id_paciente"],
            name=op.f("fk_pacientes_antecedentes_id_paciente_pacientes"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_profesional_registra"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_pacientes_antecedentes_id_profesional_registra_usuarios_internos"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_profesional_desactiva"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_pacientes_antecedentes_id_profesional_desactiva_usuarios_internos"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("categoria IN ('MEDICO', 'QUIRURGICO', 'FAMILIAR', 'TOXICOLOGICO')", name=op.f("ck_pacientes_antecedentes_categoria_antecedente_valida")),
    )
    op.create_index(op.f("ix_pacientes_antecedentes_id_paciente"), "pacientes_antecedentes", ["id_paciente"], unique=False)

    op.create_table(
        "pacientes_medicacion_habitual",
        sa.Column("id_medicacion", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_paciente", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("principio_activo_o_nombre", sa.String(length=200), nullable=False),
        sa.Column("dosis_frecuencia", sa.String(length=200), nullable=False),
        sa.Column("fecha_inicio", sa.Date(), nullable=True),
        sa.Column("fecha_registro", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("id_profesional_registra", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("id_profesional_desactiva", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("fecha_desactivacion", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_medicacion", name=op.f("pk_pacientes_medicacion_habitual")),
        sa.ForeignKeyConstraint(
            ["id_paciente"],
            ["pacientes.id_paciente"],
            name=op.f("fk_pacientes_medicacion_habitual_id_paciente_pacientes"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_profesional_registra"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_pacientes_medicacion_habitual_id_profesional_registra_usuarios_internos"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_profesional_desactiva"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_pacientes_medicacion_habitual_id_profesional_desactiva_usuarios_internos"),
            ondelete="RESTRICT",
        ),
    )
    op.create_index(op.f("ix_pacientes_medicacion_habitual_id_paciente"), "pacientes_medicacion_habitual", ["id_paciente"], unique=False)

    op.create_table(
        "historia_clinica_entradas",
        sa.Column("id_entrada", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_paciente", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_profesional", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_turno", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("estado_entrada", sa.String(length=30), nullable=False, server_default=sa.text("'BORRADOR_PENDIENTE'")),
        sa.Column("motivo_consulta", sa.String(length=500), nullable=False),
        sa.Column("evolucion_texto", sa.Text(), nullable=False),
        sa.Column("matricula_profesional_firma", sa.String(length=64), nullable=True),
        sa.Column("id_entrada_padre", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("fecha_hora_registro", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_entrada", name=op.f("pk_historia_clinica_entradas")),
        sa.ForeignKeyConstraint(
            ["id_paciente"],
            ["pacientes.id_paciente"],
            name=op.f("fk_historia_clinica_entradas_id_paciente_pacientes"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_profesional"],
            ["usuarios_internos.id_usuario"],
            name=op.f("fk_historia_clinica_entradas_id_profesional_usuarios_internos"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_turno"],
            ["turnos.id_turno"],
            name=op.f("fk_historia_clinica_entradas_id_turno_turnos"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["id_entrada_padre"],
            ["historia_clinica_entradas.id_entrada"],
            name=op.f("fk_historia_clinica_entradas_id_entrada_padre_historia_clinica_entradas"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("estado_entrada IN ('BORRADOR_PENDIENTE', 'CERRADA_INMUTABLE')", name=op.f("ck_historia_clinica_entradas_estado_entrada_valido")),
    )
    op.create_index(op.f("ix_historia_clinica_entradas_fecha_hora_registro"), "historia_clinica_entradas", ["fecha_hora_registro"], unique=False)
    op.create_index(op.f("ix_historia_clinica_entradas_id_paciente"), "historia_clinica_entradas", ["id_paciente"], unique=False)
    op.create_index(op.f("ix_historia_clinica_entradas_id_profesional"), "historia_clinica_entradas", ["id_profesional"], unique=False)
    op.create_index(op.f("ix_historia_clinica_entradas_id_turno"), "historia_clinica_entradas", ["id_turno"], unique=False)

    op.create_table(
        "documentos_adjuntos",
        sa.Column("id_documento", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_paciente", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_turno", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("categoria", sa.String(length=20), nullable=False),
        sa.Column("nombre_archivo_original", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("tamano_bytes", sa.Integer(), nullable=False),
        sa.Column("ruta_storage_privado", sa.String(length=500), nullable=False),
        sa.Column("subido_por_canal", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_documento", name=op.f("pk_documentos_adjuntos")),
        sa.UniqueConstraint("ruta_storage_privado", name=op.f("uq_documentos_adjuntos_ruta_storage_privado")),
        sa.ForeignKeyConstraint(
            ["id_paciente"],
            ["pacientes.id_paciente"],
            name=op.f("fk_documentos_adjuntos_id_paciente_pacientes"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_turno"],
            ["turnos.id_turno"],
            name=op.f("fk_documentos_adjuntos_id_turno_turnos"),
            ondelete="SET NULL",
        ),
        sa.CheckConstraint("categoria IN ('ADMINISTRATIVO', 'CLINICO')", name=op.f("ck_documentos_adjuntos_categoria_documento_valida")),
        sa.CheckConstraint("mime_type IN ('image/jpeg', 'image/png', 'application/pdf')", name=op.f("ck_documentos_adjuntos_mime_type_valido")),
        sa.CheckConstraint("tamano_bytes > 0 AND tamano_bytes <= 10485760", name=op.f("ck_documentos_adjuntos_tamano_max_10mb")),
        sa.CheckConstraint("subido_por_canal IN ('RECEPCION', 'WEB', 'WHATSAPP', 'MEDICO')", name=op.f("ck_documentos_adjuntos_canal_adjunto_valido")),
    )
    op.create_index(op.f("ix_documentos_adjuntos_id_paciente"), "documentos_adjuntos", ["id_paciente"], unique=False)
    op.create_index(op.f("ix_documentos_adjuntos_id_turno"), "documentos_adjuntos", ["id_turno"], unique=False)

    # --- 4. PostgreSQL Triggers for Medico-Legal Integrity (RN-03 & Logical Delete) ---
    op.execute(
        """
        CREATE OR REPLACE FUNCTION fn_prevent_closed_hce_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            IF OLD.estado_entrada = 'CERRADA_INMUTABLE' THEN
                RAISE EXCEPTION 'RN-03: No se permite modificar ni eliminar una evolucion clinica cerrada (CERRADA_INMUTABLE). Registre una Adenda.';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_hce_inmutable_update_delete
        BEFORE UPDATE OR DELETE ON historia_clinica_entradas
        FOR EACH ROW
        EXECUTE FUNCTION fn_prevent_closed_hce_mutation();
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION fn_prevent_basal_physical_delete()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'Integridad Clinica: Prohibido DELETE fisico sobre el Perfil Basal. Use borrado logico (activo = false).';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table_name in ("pacientes_alergias", "pacientes_antecedentes", "pacientes_medicacion_habitual"):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table_name}_no_delete
            BEFORE DELETE ON {table_name}
            FOR EACH ROW
            EXECUTE FUNCTION fn_prevent_basal_physical_delete();
            """
        )


def downgrade() -> None:
    for table_name in ("pacientes_medicacion_habitual", "pacientes_antecedentes", "pacientes_alergias"):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table_name}_no_delete ON {table_name};")
    op.execute("DROP FUNCTION IF EXISTS fn_prevent_basal_physical_delete();")

    op.execute("DROP TRIGGER IF EXISTS trg_hce_inmutable_update_delete ON historia_clinica_entradas;")
    op.execute("DROP FUNCTION IF EXISTS fn_prevent_closed_hce_mutation();")

    op.drop_table("documentos_adjuntos")
    op.drop_table("historia_clinica_entradas")
    op.drop_table("pacientes_medicacion_habitual")
    op.drop_table("pacientes_antecedentes")
    op.drop_table("pacientes_alergias")
    op.drop_table("sesiones_whatsapp_handoff")
    op.drop_table("turnos")
    op.drop_table("bloqueos_agenda")
    op.drop_table("agendas_disponibilidad")
    op.drop_table("especialidades")
    op.drop_table("pacientes")
    op.drop_table("historial_backups")
    op.drop_table("parametros_y_backups")
    op.drop_table("auditoria_accesos_hce")
    op.drop_table("usuarios_password_historial")
    op.drop_table("usuarios_internos")
