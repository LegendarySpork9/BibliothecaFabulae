"""add audio tables

Revision ID: m3n4o5p6q7r8
Revises: l2m3n4o5p6q7
Create Date: 2026-12-08 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "m3n4o5p6q7r8"
down_revision: Union[str, None] = "l2m3n4o5p6q7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "audio_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("fic_id", sa.Integer(), sa.ForeignKey("fics.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("chapter_id", sa.Integer(), sa.ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("audio_type", sa.String(20), nullable=False, server_default="basic"),
        sa.Column("voice_short_name", sa.String(100), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("status_message", sa.Text(), nullable=True),
        sa.Column("total_paragraphs", sa.Integer(), nullable=True),
        sa.Column("completed_paragraphs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
    )

    op.create_table(
        "audio_cache",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("fic_id", sa.Integer(), sa.ForeignKey("fics.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("chapter_id", sa.Integer(), sa.ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("audio_type", sa.String(20), nullable=False, server_default="basic"),
        sa.Column("voice_short_name", sa.String(100), nullable=False),
        sa.Column("paragraph_count", sa.Integer(), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("directory_path", sa.Text(), nullable=False),
        sa.Column("is_favourite_fic", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("last_listened", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "audio_storage_config",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("max_budget_mb", sa.Integer(), nullable=False, server_default="5000"),
        sa.Column("cache_ttl_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("favourite_retention_permanent", sa.Boolean(), nullable=False, server_default=sa.text("1")),
    )

    op.execute(
        "INSERT INTO audio_storage_config (id, max_budget_mb, cache_ttl_days, favourite_retention_permanent) "
        "VALUES (1, 5000, 7, 1)"
    )


def downgrade() -> None:
    op.drop_table("audio_storage_config")
    op.drop_table("audio_cache")
    op.drop_table("audio_jobs")
