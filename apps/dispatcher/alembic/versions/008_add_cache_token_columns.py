"""add cache token columns to token_usage

Revision ID: 008
Revises: 007
Create Date: 2026-04-25 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "008"
down_revision: Union[str, None] = "007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("token_usage", sa.Column("cache_creation_tokens", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("token_usage", sa.Column("cache_read_tokens", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("token_usage", "cache_read_tokens")
    op.drop_column("token_usage", "cache_creation_tokens")
