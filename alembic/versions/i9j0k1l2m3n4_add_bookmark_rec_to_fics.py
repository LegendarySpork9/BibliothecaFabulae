"""add bookmark rec to fics

Revision ID: i9j0k1l2m3n4
Revises: h8i9j0k1l2m3
Create Date: 2026-11-27 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "i9j0k1l2m3n4"
down_revision: Union[str, None] = "h8i9j0k1l2m3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("fics") as batch_op:
        batch_op.add_column(sa.Column("bookmark_rec", sa.Boolean(), nullable=True))
        batch_op.add_column(sa.Column("bookmark_private", sa.Boolean(), nullable=True))
        batch_op.add_column(sa.Column("bookmark_tags_json", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("fics") as batch_op:
        batch_op.drop_column("bookmark_tags_json")
        batch_op.drop_column("bookmark_private")
        batch_op.drop_column("bookmark_rec")
