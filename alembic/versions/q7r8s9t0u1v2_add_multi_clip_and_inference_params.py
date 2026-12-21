"""add multi clip and inference params

Revision ID: q7r8s9t0u1v2
Revises: p6q7r8s9t0u1
Create Date: 2026-12-14 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "q7r8s9t0u1v2"
down_revision: Union[str, None] = "p6q7r8s9t0u1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "voice_profile_clips",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("voice_profile_id", sa.Integer(), sa.ForeignKey("voice_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("clip_path", sa.Text(), nullable=False),
        sa.Column("clip_duration_seconds", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("clip_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("original_filename", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_voice_profile_clips_profile_id", "voice_profile_clips", ["voice_profile_id"])

    with op.batch_alter_table("voice_profiles") as batch_op:
        batch_op.add_column(sa.Column("temperature", sa.Float(), nullable=False, server_default="0.65"))
        batch_op.add_column(sa.Column("repetition_penalty", sa.Float(), nullable=False, server_default="2.0"))
        batch_op.add_column(sa.Column("top_k", sa.Integer(), nullable=False, server_default="50"))
        batch_op.add_column(sa.Column("top_p", sa.Float(), nullable=False, server_default="0.85"))
        batch_op.add_column(sa.Column("speed", sa.Float(), nullable=False, server_default="1.0"))
        batch_op.add_column(sa.Column("gpt_cond_len", sa.Integer(), nullable=False, server_default="30"))

    op.execute("""
        INSERT INTO voice_profile_clips (voice_profile_id, clip_path, clip_duration_seconds, clip_order, original_filename)
        SELECT id, reference_clip_path, clip_duration_seconds, 0, 'reference.wav'
        FROM voice_profiles
        WHERE reference_clip_path IS NOT NULL AND reference_clip_path != ''
    """)


def downgrade() -> None:
    with op.batch_alter_table("voice_profiles") as batch_op:
        batch_op.drop_column("gpt_cond_len")
        batch_op.drop_column("speed")
        batch_op.drop_column("top_p")
        batch_op.drop_column("top_k")
        batch_op.drop_column("repetition_penalty")
        batch_op.drop_column("temperature")

    op.drop_table("voice_profile_clips")
