"""doctor_schedule_overrides

Revision ID: 20261215_0003
Revises: 20261201_0002
Create Date: 2026-12-15 02:45:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261215_0003"
down_revision: Union[str, None] = "20261201_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agenda_excepciones_dia",
        sa.Column("id_excepcion", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "id_profesional",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("usuarios_internos.id_usuario", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "id_especialidad",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("especialidades.id_especialidad", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("no_atiende", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("hora_inicio", sa.Time(), nullable=True),
        sa.Column("hora_fin", sa.Time(), nullable=True),
        sa.Column("duracion_minutos", sa.Integer(), nullable=False, server_default=sa.text("30")),
        sa.Column("motivo", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("id_profesional", "fecha", name="uq_excepcion_profesional_fecha"),
        sa.CheckConstraint("duracion_minutos > 0", name="excepcion_duracion_positiva"),
        sa.CheckConstraint(
            "no_atiende = true OR (hora_inicio IS NOT NULL AND hora_fin IS NOT NULL "
            "AND hora_fin > hora_inicio AND id_especialidad IS NOT NULL)",
            name="excepcion_rango_valido",
        ),
    )
    op.create_index("ix_agenda_excepciones_dia_id_profesional", "agenda_excepciones_dia", ["id_profesional"])
    op.create_index("ix_agenda_excepciones_dia_id_especialidad", "agenda_excepciones_dia", ["id_especialidad"])
    op.create_index("ix_agenda_excepciones_dia_fecha", "agenda_excepciones_dia", ["fecha"])


def downgrade() -> None:
    op.drop_index("ix_agenda_excepciones_dia_fecha", table_name="agenda_excepciones_dia")
    op.drop_index("ix_agenda_excepciones_dia_id_especialidad", table_name="agenda_excepciones_dia")
    op.drop_index("ix_agenda_excepciones_dia_id_profesional", table_name="agenda_excepciones_dia")
    op.drop_table("agenda_excepciones_dia")
