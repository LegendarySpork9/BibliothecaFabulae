"""add pronunciation overrides

Revision ID: r8s9t0u1v2w3
Revises: q7r8s9t0u1v2
Create Date: 2026-12-14 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "r8s9t0u1v2w3"
down_revision: Union[str, None] = "q7r8s9t0u1v2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pronunciation_overrides",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("word", sa.String(255), nullable=False),
        sa.Column("replacement", sa.String(255), nullable=False),
        sa.Column("case_sensitive", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_pronunciation_overrides_word", "pronunciation_overrides", ["word"], unique=True)


def downgrade() -> None:
    op.drop_table("pronunciation_overrides")
