import pytest
from sqlmodel import Session, create_engine, SQLModel
from app.models import Run, Job
from app.scheduler import mark_jobs_ready

@pytest.fixture
def sync_engine():
    eng = create_engine("sqlite:///:memory:")
    SQLModel.metadata.create_all(eng)
    yield eng
    SQLModel.metadata.drop_all(eng)

def _make_run(session) -> Run:
    run = Run(task_description="test")
    session.add(run)
    session.commit()
    session.refresh(run)
    return run

def test_mark_jobs_ready_when_deps_complete(sync_engine):
    with Session(sync_engine) as s:
        run = _make_run(s)
        j0 = Job(run_id=run.id, index=0, role="solution_designer",
                 model="claude-sonnet-4-6", description="design",
                 depends_on=[], status="completed")
        j1 = Job(run_id=run.id, index=1, role="backend_developer",
                 model="ollama/codellama:13b", description="implement",
                 depends_on=[0], status="pending")
        s.add_all([j0, j1])
        s.commit()
        changed = mark_jobs_ready(s, run.id)
        s.commit()
        s.refresh(j1)
    assert j1.status == "ready"
    assert changed == 1

def test_mark_jobs_ready_skips_when_dep_not_complete(sync_engine):
    with Session(sync_engine) as s:
        run = _make_run(s)
        j0 = Job(run_id=run.id, index=0, role="solution_designer",
                 model="claude-sonnet-4-6", description="design",
                 depends_on=[], status="running")
        j1 = Job(run_id=run.id, index=1, role="backend_developer",
                 model="ollama/codellama:13b", description="implement",
                 depends_on=[0], status="pending")
        s.add_all([j0, j1])
        s.commit()
        changed = mark_jobs_ready(s, run.id)
        s.commit()
        s.refresh(j1)
    assert j1.status == "pending"
    assert changed == 0

def test_no_deps_job_immediately_ready(sync_engine):
    with Session(sync_engine) as s:
        run = _make_run(s)
        j0 = Job(run_id=run.id, index=0, role="solution_designer",
                 model="claude-sonnet-4-6", description="design",
                 depends_on=[], status="pending")
        s.add(j0)
        s.commit()
        mark_jobs_ready(s, run.id)
        s.commit()
        s.refresh(j0)
    assert j0.status == "ready"
