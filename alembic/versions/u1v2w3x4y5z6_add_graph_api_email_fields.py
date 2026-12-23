"""add graph api email fields

Revision ID: u1v2w3x4y5z6
Revises: t0u1v2w3x4y5
Create Date: 2026-12-22 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "u1v2w3x4y5z6"
down_revision: Union[str, None] = "t0u1v2w3x4y5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("settings", sa.Column("graph_tenant_id", sa.String(255), nullable=True))
    op.add_column("settings", sa.Column("graph_client_id", sa.String(255), nullable=True))
    op.add_column("settings", sa.Column("graph_client_secret_encrypted", sa.Text(), nullable=True))
    op.add_column("settings", sa.Column("graph_sender_address", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("settings", "graph_sender_address")
    op.drop_column("settings", "graph_client_secret_encrypted")
    op.drop_column("settings", "graph_client_id")
    op.drop_column("settings", "graph_tenant_id")
