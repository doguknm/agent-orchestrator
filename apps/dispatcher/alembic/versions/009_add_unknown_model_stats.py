"""add unknown_model_stats table

Revision ID: 009
Revises: 008
Create Date: 2026-04-28 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "009"
down_revision: Union[str, None] = "008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "unknown_model_stats",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("model_string", sa.Text(), nullable=False),
        sa.Column("client_id", sa.Text(), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_seen", sa.TIMESTAMP(timezone=False), nullable=False),
        sa.Column("last_seen", sa.TIMESTAMP(timezone=False), nullable=False),
        sa.UniqueConstraint("model_string", "client_id", name="uq_unknown_model_stats_model_client"),
    )


def downgrade() -> None:
    op.drop_table("unknown_model_stats")
