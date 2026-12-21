"""add speaker name aliases

Revision ID: p6q7r8s9t0u1
Revises: o5p6q7r8s9t0
Create Date: 2026-12-10 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "p6q7r8s9t0u1"
down_revision: Union[str, None] = "o5p6q7r8s9t0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "speaker_name_aliases",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("speaker_name", sa.String(255), nullable=False),
        sa.Column("character_id", sa.Integer(), sa.ForeignKey("characters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.UniqueConstraint("speaker_name", name="uq_speaker_name_alias"),
    )
    op.create_index("ix_speaker_name_aliases_speaker_name", "speaker_name_aliases", ["speaker_name"])
    op.create_index("ix_speaker_name_aliases_character_id", "speaker_name_aliases", ["character_id"])


def downgrade() -> None:
    op.drop_table("speaker_name_aliases")
