from datetime import datetime, timezone
from typing import Any
from uuid import uuid4, UUID
import uuid
from sqlmodel import SQLModel, Field
from sqlalchemy import Column, JSON, UniqueConstraint


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Run(SQLModel, table=True):
    __tablename__ = "runs"
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    task_description: str
    routing_mode: str = "manual"
    pm_model: str = "claude-haiku-4-5"
    brainstorm_enabled: bool = False
    status: str = "pending"
    created_at: datetime = Field(default_factory=_now)
    completed_at: datetime | None = None
    preferred_provider: str | None = None
    agent_models: dict[str, str] | None = Field(default=None, sa_column=Column(JSON))
    brainstorm_history: list | None = Field(default=None, sa_column=Column(JSON))

class Job(SQLModel, table=True):
    __tablename__ = "jobs"
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    run_id: UUID = Field(foreign_key="runs.id")
    index: int
    role: str
    model: str
    description: str
    depends_on: list[int] = Field(default_factory=list, sa_column=Column(JSON))
    status: str = "pending"
    input_context: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    output: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    complexity: int | None = None
    estimated_tokens: int | None = None
    revision_count: int = 0
    started_at: datetime | None = None
    completed_at: datetime | None = None
    actual_tokens: int | None = None
    # Checkpoint fields (migration 007)
    checkpoint_reason: str | None = None          # why the job is paused
    superseded_by: UUID | None = Field(default=None, foreign_key="jobs.id")  # FK → newer Job
    retry_of: UUID | None = Field(default=None, foreign_key="jobs.id")       # FK → older Job

class SSEEvent(SQLModel, table=True):
    __tablename__ = "sse_events"
    id: int | None = Field(default=None, primary_key=True)
    run_id: UUID = Field(foreign_key="runs.id")
    job_id: UUID | None = Field(default=None, foreign_key="jobs.id")
    event_type: str
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_now)

class ContextSource(SQLModel, table=True):
    __tablename__ = "context_sources"
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    run_id: UUID = Field(foreign_key="runs.id")
    source_type: str
    source_path: str
    indexed_at: datetime | None = None

class AppSetting(SQLModel, table=True):
    __tablename__ = "app_settings"
    key: str = Field(primary_key=True, max_length=50)
    value: str
    updated_at: datetime = Field(default_factory=_now)

class UnknownModelStat(SQLModel, table=True):
    __tablename__ = "unknown_model_stats"
    __table_args__ = (UniqueConstraint("model_string", "client_id", name="uq_unknown_model_stats_model_client"),)
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    model_string: str
    client_id: str
    request_count: int = Field(default=1)
    first_seen: datetime = Field(default_factory=_now)
    last_seen: datetime = Field(default_factory=_now)
