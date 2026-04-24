from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Literal
from sqlalchemy import select, delete as sa_delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_session
from app.models import Run, Job, SSEEvent, ContextSource, TokenUsage

router = APIRouter(prefix="/runs", tags=["runs"])


class CreateRunRequest(BaseModel):
    task_description: str
    routing_mode: str = "manual"
    pm_model: str = "openai/gpt-4o-mini"
    brainstorm_enabled: bool = False
    preferred_provider: Literal["openai", "gemini", "anthropic", "local"] | None = None
    agent_models: dict[str, str] | None = None  # per-role model overrides (manual mode)



@router.post("", status_code=201)
async def create_run(body: CreateRunRequest, session: AsyncSession = Depends(get_session)):
    run = Run(**body.model_dump())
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
        initial_job = Job(
            run_id=run.id,
            index=0,
            role="planner",
            model=body.pm_model,
            description=body.task_description,
            status="ready",
            input_context={"preferred_provider": run.preferred_provider},
        )

    session.add(initial_job)
    await session.commit()
    await session.refresh(run)
    return run


@router.get("")
async def list_runs(session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(Run).order_by(Run.created_at.desc())
    )
    return result.scalars().all()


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
    await session.execute(sa_delete(TokenUsage).where(TokenUsage.run_id == run_id))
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

