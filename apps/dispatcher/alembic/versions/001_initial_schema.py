"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-04-21
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

revision = "001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "runs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("task_description", sa.Text, nullable=False),
        sa.Column("routing_mode", sa.String(20), nullable=False, server_default="manual"),
        sa.Column("pm_model", sa.String(100), nullable=False, server_default="claude-haiku-4-5"),
        sa.Column("brainstorm_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("completed_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.create_table(
        "jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", UUID(as_uuid=True), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column("index", sa.Integer, nullable=False),
        sa.Column("role", sa.String(60), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("depends_on", JSONB, nullable=False, server_default="[]"),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("input_context", JSONB, nullable=True),
        sa.Column("output", JSONB, nullable=True),
        sa.Column("complexity", sa.Integer, nullable=True),
        sa.Column("estimated_tokens", sa.Integer, nullable=True),
        sa.Column("started_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("completed_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.create_index("ix_jobs_run_status", "jobs", ["run_id", "status"])
    op.create_index("ix_jobs_run_index", "jobs", ["run_id", "index"])
    op.create_table(
        "sse_events",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("run_id", UUID(as_uuid=True), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column("job_id", UUID(as_uuid=True), sa.ForeignKey("jobs.id"), nullable=True),
        sa.Column("event_type", sa.String(60), nullable=False),
        sa.Column("payload", JSONB, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False),
    )
    op.create_index("ix_sse_events_run_id", "sse_events", ["run_id", "id"])
    op.create_table(
        "context_sources",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", UUID(as_uuid=True), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False),
        sa.Column("source_path", sa.Text, nullable=False),
        sa.Column("indexed_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.create_index("ix_context_sources_run_id", "context_sources", ["run_id"])

def downgrade() -> None:
    op.drop_table("context_sources")
    op.drop_table("sse_events")
    op.drop_table("jobs")
    op.drop_table("runs")
