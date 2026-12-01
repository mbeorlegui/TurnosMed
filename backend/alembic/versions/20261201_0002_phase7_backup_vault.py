"""phase7_backup_vault

Revision ID: 20261201_0002
Revises: 20261130_0001
Create Date: 2026-12-01 14:15:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261201_0002"
down_revision: Union[str, None] = "20261130_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("parametros_y_backups", sa.Column("recovery_key_encrypted", sa.Text(), nullable=True))
    op.add_column("parametros_y_backups", sa.Column("recovery_key_fingerprint", sa.String(length=64), nullable=True))
    op.add_column(
        "parametros_y_backups",
        sa.Column("recovery_key_emitted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("parametros_y_backups", sa.Column("backup_auto_password_encrypted", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("parametros_y_backups", "backup_auto_password_encrypted")
    op.drop_column("parametros_y_backups", "recovery_key_emitted_at")
    op.drop_column("parametros_y_backups", "recovery_key_fingerprint")
    op.drop_column("parametros_y_backups", "recovery_key_encrypted")
