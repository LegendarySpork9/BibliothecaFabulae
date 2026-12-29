"""add backup_retain_count and completion_status

Revision ID: w3x4y5z6a7b8
Revises: v2w3x4y5z6a7
Create Date: 2026-12-23 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "w3x4y5z6a7b8"
down_revision: Union[str, None] = "v2w3x4y5z6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("settings", sa.Column("backup_retain_count", sa.Integer(), server_default="5", nullable=True))
    op.add_column("fics", sa.Column("completion_status", sa.String(20), server_default="unknown", nullable=True))
    op.add_column("scanner_discoveries", sa.Column("completion_status", sa.String(20), server_default="unknown", nullable=True))

    op.execute("UPDATE fics SET completion_status = 'complete' WHERE is_complete = 1")
    op.execute("UPDATE fics SET completion_status = 'unknown' WHERE is_complete = 0 OR is_complete IS NULL")
    op.execute("UPDATE scanner_discoveries SET completion_status = 'complete' WHERE is_complete = 1")
    op.execute("UPDATE scanner_discoveries SET completion_status = 'unknown' WHERE is_complete = 0 OR is_complete IS NULL")


def downgrade() -> None:
    op.drop_column("scanner_discoveries", "completion_status")
    op.drop_column("fics", "completion_status")
    op.drop_column("settings", "backup_retain_count")
