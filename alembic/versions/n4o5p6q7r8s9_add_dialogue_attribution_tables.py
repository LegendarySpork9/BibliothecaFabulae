"""add dialogue attribution tables

Revision ID: n4o5p6q7r8s9
Revises: m3n4o5p6q7r8
Create Date: 2026-12-09 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "n4o5p6q7r8s9"
down_revision: Union[str, None] = "m3n4o5p6q7r8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "dialogue_attributions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("chapter_id", sa.Integer(), sa.ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("paragraph_index", sa.Integer(), nullable=False),
        sa.Column("segment_type", sa.String(20), nullable=False),
        sa.Column("speaker_name", sa.String(255), nullable=True),
        sa.Column("character_id", sa.Integer(), sa.ForeignKey("characters.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_manual_edit", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.UniqueConstraint("chapter_id", "paragraph_index", name="uq_dialogue_chapter_paragraph"),
    )

    op.create_table(
        "chapter_nlp_status",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("chapter_id", sa.Integer(), sa.ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, unique=True, index=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("engine", sa.String(30), nullable=False, server_default="heuristic"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("processed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "gendered_voice_config",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("fic_id", sa.Integer(), sa.ForeignKey("fics.id", ondelete="CASCADE"), nullable=True, unique=True, index=True),
        sa.Column("narrator_voice", sa.String(100), nullable=False),
        sa.Column("male_voice", sa.String(100), nullable=False),
        sa.Column("female_voice", sa.String(100), nullable=False),
        sa.Column("unknown_voice", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )

    op.execute(
        "INSERT INTO gendered_voice_config (id, fic_id, narrator_voice, male_voice, female_voice) "
        "VALUES (1, NULL, 'en-US-AriaNeural', 'en-US-GuyNeural', 'en-US-JennyNeural')"
    )

    with op.batch_alter_table("audio_cache") as batch_op:
        batch_op.add_column(sa.Column("voice_config_hash", sa.String(64), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("audio_cache") as batch_op:
        batch_op.drop_column("voice_config_hash")

    op.drop_table("gendered_voice_config")
    op.drop_table("chapter_nlp_status")
    op.drop_table("dialogue_attributions")
