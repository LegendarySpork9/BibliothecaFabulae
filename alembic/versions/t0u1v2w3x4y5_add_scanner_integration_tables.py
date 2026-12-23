"""add scanner integration tables

Revision ID: t0u1v2w3x4y5
Revises: s9t0u1v2w3x4
Create Date: 2026-12-21 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "t0u1v2w3x4y5"
down_revision: Union[str, None] = "s9t0u1v2w3x4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "scanner_discoveries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scanner_tag", sa.String(500), nullable=False, index=True),
        sa.Column("source_site", sa.String(50), nullable=False),
        sa.Column("source_id", sa.String(100), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("title", sa.String(500), nullable=True),
        sa.Column("authors_json", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("word_count", sa.Integer(), nullable=True),
        sa.Column("chapter_count", sa.String(20), nullable=True),
        sa.Column("is_complete", sa.Boolean(), nullable=True),
        sa.Column("rating", sa.String(50), nullable=True),
        sa.Column("is_restricted", sa.Boolean(), server_default="0"),
        sa.Column("date_posted", sa.DateTime(), nullable=True),
        sa.Column("is_archived", sa.Boolean(), server_default="0", index=True),
        sa.Column("is_dismissed", sa.Boolean(), server_default="0", index=True),
        sa.Column("archived_fic_id", sa.Integer(), nullable=True),
        sa.Column("enrichment_status", sa.String(20), server_default="pending", index=True),
        sa.Column("enrichment_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("scanner_tag", "source_site", "source_id", name="uq_scanner_discovery"),
    )

    op.create_table(
        "scanner_sync_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scanner_tag", sa.String(500), unique=True, nullable=False),
        sa.Column("last_seen_work_count", sa.Integer(), server_default="0"),
        sa.Column("last_checked", sa.DateTime(), nullable=True),
    )

    with op.batch_alter_table("settings") as batch_op:
        batch_op.add_column(sa.Column("scanner_config_path", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("settings") as batch_op:
        batch_op.drop_column("scanner_config_path")

    op.drop_table("scanner_sync_state")
    op.drop_table("scanner_discoveries")
