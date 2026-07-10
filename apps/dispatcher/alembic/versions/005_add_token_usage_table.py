"""add token_usage table

Revision ID: 005
Revises: 004
Create Date: 2026-04-23 01:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('token_usage',
    sa.Column('id', UUID(as_uuid=True), nullable=False),
    sa.Column('job_id', UUID(as_uuid=True), nullable=False),
    sa.Column('run_id', UUID(as_uuid=True), nullable=False),
    sa.Column('role', sa.String(), nullable=False),
    sa.Column('model', sa.String(), nullable=False),
    sa.Column('complexity', sa.Integer(), nullable=True),
    sa.Column('estimated_tokens', sa.Integer(), nullable=True),
    sa.Column('actual_tokens', sa.Integer(), nullable=False),
    sa.Column('recorded_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['job_id'], ['jobs.id'], ),
    sa.ForeignKeyConstraint(['run_id'], ['runs.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_token_usage_job_id'), 'token_usage', ['job_id'], unique=False)
    op.create_index(op.f('ix_token_usage_run_id'), 'token_usage', ['run_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_token_usage_run_id'), table_name='token_usage')
    op.drop_index(op.f('ix_token_usage_job_id'), table_name='token_usage')
    op.drop_table('token_usage')
