"""Drop token_usage table

Revision ID: 010
Revises: 009
Create Date: 2026-04-28
"""
from alembic import op

revision = "010"
down_revision = "009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("token_usage")


def downgrade() -> None:
    pass
