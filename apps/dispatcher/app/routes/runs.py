import uuid
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from typing import Literal
from sqlalchemy import select, text, delete as sa_delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_session
from app.models import Run, Job, SSEEvent, ContextSource, _now
from app.config import settings

router = APIRouter(prefix="/runs", tags=["runs"])


@router.get("", status_code=200)
async def list_runs(session: AsyncSession = Depends(get_session)):
    """List all runs in reverse-chronological order (for the sidebar)."""
    result = await session.execute(
        select(Run).order_by(Run.created_at.desc())
    )
    runs = result.scalars().all()
    return [
        {
            "id": str(r.id),
            "task_description": r.task_description,
            "status": r.status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in runs
    ]


class CreateRunRequest(BaseModel):
    task_description: str
    routing_mode: str = "manual"
    pm_model: str = "openai/gpt-4o-mini"
    brainstorm_enabled: bool = False
    preferred_provider: Literal["openai", "gemini", "anthropic", "local"] | None = None
    agent_models: dict[str, str] | None = None  # per-role model overrides (manual mode)
    client_id: str | None = None


def _is_known_model(model_str: str, registry) -> bool:
    known = {m.id for p in registry.list_all() for m in p.models}
    return model_str in known


async def _log_unknown_models(model_strings: list[str], client_id: str, session: AsyncSession, registry) -> None:
    for model_str in model_strings:
        if _is_known_model(model_str, registry):
            continue
        await session.execute(
            text(
                """
                INSERT INTO unknown_model_stats (id, model_string, client_id, request_count, first_seen, last_seen)
                VALUES (:id, :model_string, :client_id, 1, :now, :now)
                ON CONFLICT (model_string, client_id)
                DO UPDATE SET request_count = unknown_model_stats.request_count + 1, last_seen = :now
                """
            ),
            {
                "id": uuid.uuid4(),
                "model_string": model_str,
                "client_id": client_id,
                "now": _now(),
            },
        )


@router.post("", status_code=201)
async def create_run(body: CreateRunRequest, request: Request, session: AsyncSession = Depends(get_session)):
    run = Run(**body.model_dump(exclude={"client_id"}))
    session.add(run)
    await session.flush()

    if body.brainstorm_enabled:
        initial_job = Job(
            run_id=run.id,
            index=0,
            role="project_manager",
            model=body.pm_model,
            description=body.task_description,
            status="ready",
        )
    else:
        routing_recs = []
        if settings.tokeninspector_url:
            try:
                import httpx
                async with httpx.AsyncClient(timeout=2.0) as client:
                    resp = await client.get(
                        f"{settings.tokeninspector_url}/api/analytics/routing-recommendations",
                        params={"project": "myprojectteam"},
                    )
                    if resp.status_code == 200:
                        routing_recs = resp.json()
            except Exception:
                pass
        initial_job = Job(
            run_id=run.id,
            index=0,
            role="planner",
            model=body.pm_model,
            description=body.task_description,
            status="ready",
            input_context={
                "preferred_provider": run.preferred_provider,
                "routing_recommendations": routing_recs,
            },
        )

    session.add(initial_job)

    models_to_check = list(body.agent_models.values()) if body.agent_models else []
    registry = request.state.provider_registry
    await _log_unknown_models(models_to_check, body.client_id or "unknown", session, registry)

    await session.commit()
    await session.refresh(run)
    return run


@router.get("/{run_id}")
async def get_run(run_id: UUID, session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.delete("/{run_id}", status_code=204)
async def delete_run(run_id: UUID, session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    # Delete children before parent (no cascade configured)
    await session.execute(sa_delete(SSEEvent).where(SSEEvent.run_id == run_id))
    await session.execute(sa_delete(ContextSource).where(ContextSource.run_id == run_id))
    await session.execute(sa_delete(Job).where(Job.run_id == run_id))
    await session.delete(run)
    await session.commit()


class ApproveRunRequest(BaseModel):
    agent_models: dict[str, str]  # role → chosen model, from the review panel

@router.post("/{run_id}/approve", status_code=200)
async def approve_run(
    run_id: UUID,
    body: ApproveRunRequest,
    session: AsyncSession = Depends(get_session),
):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status != "awaiting_approval":
        raise HTTPException(status_code=409, detail=f"Run is not awaiting approval (status={run.status})")

    # Store the user's confirmed model choices
    run.agent_models = body.agent_models
    run.status = "pending"  # reset so execute_job can mark it running
    session.add(run)
    await session.commit()

    # Find the planner job and read its stored subtask_list output
    result = await session.execute(
        select(Job).where(Job.run_id == run_id, Job.role == "planner")
    )
    planner_job = result.scalars().first()
    if planner_job is None or not planner_job.output:
        raise HTTPException(status_code=500, detail="Planner output not found")

    # Import here to avoid circular; dispatcher.py exposes these
    from app.dispatcher import _spawn_subtasks, _inject_input_contexts, _promote_ready_jobs

    await _spawn_subtasks(planner_job.output, run_id, session, str(run_id), run)
    await _inject_input_contexts(run_id, session)
    await _promote_ready_jobs(run_id, session, str(run_id))

    await session.refresh(run)
    return run


class HumanInputRequest(BaseModel):
    message: str

@router.post("/{run_id}/human_input")
async def human_input(run_id: UUID, body: HumanInputRequest,
                      session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")

    history = run.brainstorm_history or []
    history.append({"role": "user", "content": body.message})
    run.brainstorm_history = history

    last_pm_job_res = await session.execute(
        select(Job).where(Job.run_id == run_id, Job.role == "project_manager").order_by(Job.index.desc()).limit(1)
    )
    last_pm_job = last_pm_job_res.scalars().first()
    if not last_pm_job:
        raise HTTPException(status_code=404, detail="Project Manager job not found")

    new_pm_job = Job(
        run_id=run.id,
        index=last_pm_job.index + 1,
        role="project_manager",
        model=run.pm_model,
        description=run.task_description,
        status="ready",
        depends_on=[last_pm_job.index],
        input_context={"history": run.brainstorm_history, "finalize": False}
    )
    session.add(new_pm_job)
    await session.commit()
    return {"status": "ok"}


class PlanRequest(BaseModel):
    message: str = ""

@router.post("/{run_id}/plan")
async def plan(run_id: UUID, body: PlanRequest,
               session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")

    history = run.brainstorm_history or []
    if body.message:
        history.append({"role": "user", "content": body.message})
    run.brainstorm_history = history

    last_pm_job_res = await session.execute(
        select(Job).where(Job.run_id == run_id, Job.role == "project_manager").order_by(Job.index.desc()).limit(1)
    )
    last_pm_job = last_pm_job_res.scalars().first()
    if not last_pm_job:
        raise HTTPException(status_code=404, detail="Project Manager job not found")

    final_pm_job = Job(
        run_id=run.id,
        index=last_pm_job.index + 1,
        role="project_manager",
        model=run.pm_model,
        description=run.task_description,
        status="ready",
        depends_on=[last_pm_job.index],
        input_context={"history": run.brainstorm_history, "finalize": True}
    )
    session.add(final_pm_job)
    await session.commit()
    return {"status": "ok"}

