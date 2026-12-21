"""add character voice tables

Revision ID: o5p6q7r8s9t0
Revises: n4o5p6q7r8s9
Create Date: 2026-12-10 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "o5p6q7r8s9t0"
down_revision: Union[str, None] = "n4o5p6q7r8s9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "voice_profiles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("reference_clip_path", sa.Text(), nullable=False),
        sa.Column("clip_duration_seconds", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="upload"),
        sa.Column("source_metadata", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )

    op.create_table(
        "character_voice_assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("character_id", sa.Integer(), sa.ForeignKey("characters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("voice_profile_id", sa.Integer(), sa.ForeignKey("voice_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.UniqueConstraint("character_id", name="uq_character_voice_assignment"),
    )
    op.create_index("ix_character_voice_assignments_character_id", "character_voice_assignments", ["character_id"])
    op.create_index("ix_character_voice_assignments_voice_profile_id", "character_voice_assignments", ["voice_profile_id"])

    op.create_table(
        "gpu_machine_config",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("mode", sa.String(20), nullable=False, server_default="disabled"),
        sa.Column("worker_url", sa.Text(), nullable=True),
        sa.Column("api_key", sa.Text(), nullable=True),
        sa.Column("last_health_check", sa.DateTime(), nullable=True),
        sa.Column("last_health_status", sa.String(20), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )

    op.execute(
        "INSERT INTO gpu_machine_config (id, mode) VALUES (1, 'disabled')"
    )

    op.create_table(
        "gpu_job_queue",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("audio_job_id", sa.Integer(), sa.ForeignKey("audio_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("fic_id", sa.Integer(), sa.ForeignKey("fics.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chapter_id", sa.Integer(), sa.ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("status_message", sa.Text(), nullable=True),
        sa.Column("paragraphs_total", sa.Integer(), nullable=True),
        sa.Column("paragraphs_completed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("voice_profiles_needed", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_gpu_job_queue_audio_job_id", "gpu_job_queue", ["audio_job_id"])
    op.create_index("ix_gpu_job_queue_fic_id", "gpu_job_queue", ["fic_id"])


def downgrade() -> None:
    op.drop_table("gpu_job_queue")
    op.drop_table("gpu_machine_config")
    op.drop_table("character_voice_assignments")
    op.drop_table("voice_profiles")
