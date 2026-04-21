import pytest
from sqlmodel import Session, create_engine, SQLModel
from app.models import Run, Job, SSEEvent, ContextSource
from uuid import UUID

@pytest.fixture
def engine():
    eng = create_engine("sqlite:///:memory:")
    SQLModel.metadata.create_all(eng)
    yield eng
    SQLModel.metadata.drop_all(eng)

def test_run_defaults(engine):
    with Session(engine) as s:
        run = Run(task_description="Build a login page")
        s.add(run)
        s.commit()
        s.refresh(run)
    assert run.id is not None
    assert run.status == "pending"
    assert run.routing_mode == "manual"
    assert run.brainstorm_enabled is False

def test_job_depends_on_stored_as_list(engine):
    with Session(engine) as s:
        run = Run(task_description="x")
        s.add(run)
        s.commit()
        job = Job(
            run_id=run.id, index=1, role="backend_developer",
            model="ollama/codellama:13b", description="implement auth",
            depends_on=[0], status="pending",
        )
        s.add(job)
        s.commit()
        s.refresh(job)
    assert job.depends_on == [0]

def test_sse_event_stored(engine):
    with Session(engine) as s:
        run = Run(task_description="y")
        s.add(run)
        s.commit()
        evt = SSEEvent(run_id=run.id, event_type="run_started", payload={"msg": "hi"})
        s.add(evt)
        s.commit()
        s.refresh(evt)
    assert evt.id is not None
    assert evt.event_type == "run_started"
