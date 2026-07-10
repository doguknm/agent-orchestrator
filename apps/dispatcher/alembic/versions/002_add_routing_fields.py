"""add preferred_provider and agent_models to runs

Revision ID: 002
Revises: 001
Create Date: 2026-04-22
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("runs", sa.Column("preferred_provider", sa.String(20), nullable=True))
    op.add_column("runs", sa.Column("agent_models", JSONB, nullable=True))


def downgrade() -> None:
    op.drop_column("runs", "agent_models")
    op.drop_column("runs", "preferred_provider")
