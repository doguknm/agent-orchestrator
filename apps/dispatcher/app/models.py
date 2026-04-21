from datetime import datetime, timezone
from typing import Any
from uuid import uuid4, UUID
from sqlmodel import SQLModel, Field, Column
from sqlalchemy import JSON

def _now() -> datetime:
    return datetime.now(timezone.utc)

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
    started_at: datetime | None = None
    completed_at: datetime | None = None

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
