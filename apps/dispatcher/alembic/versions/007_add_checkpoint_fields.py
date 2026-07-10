"""add checkpoint fields to jobs

Revision ID: 007
Revises: 006
Create Date: 2026-04-24 12:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "007"
down_revision: Union[str, None] = "006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("checkpoint_reason", sa.Text(), nullable=True))
    op.add_column("jobs", sa.Column("superseded_by", sa.UUID(), nullable=True))
    op.add_column("jobs", sa.Column("retry_of", sa.UUID(), nullable=True))
    op.create_foreign_key(
        "fk_jobs_superseded_by", "jobs", "jobs", ["superseded_by"], ["id"]
    )
    op.create_foreign_key(
        "fk_jobs_retry_of", "jobs", "jobs", ["retry_of"], ["id"]
    )


def downgrade() -> None:
    op.drop_constraint("fk_jobs_superseded_by", "jobs", type_="foreignkey")
    op.drop_constraint("fk_jobs_retry_of", "jobs", type_="foreignkey")
    op.drop_column("jobs", "retry_of")
    op.drop_column("jobs", "superseded_by")
    op.drop_column("jobs", "checkpoint_reason")
