"""add voice quality fields

Revision ID: s9t0u1v2w3x4
Revises: r8s9t0u1v2w3
Create Date: 2026-12-20 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "s9t0u1v2w3x4"
down_revision: Union[str, None] = "r8s9t0u1v2w3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("voice_profiles", sa.Column("cleanup_voice", sa.Boolean(), nullable=False, server_default="0"))
    op.add_column("voice_profiles", sa.Column("seed", sa.Integer(), nullable=True))
    op.execute("UPDATE voice_profiles SET gpt_cond_len = 12 WHERE gpt_cond_len = 30")


def downgrade() -> None:
    op.drop_column("voice_profiles", "seed")
    op.drop_column("voice_profiles", "cleanup_voice")
