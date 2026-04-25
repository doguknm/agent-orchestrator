from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_session
from app.models import Job, Run
from app.dispatcher import STOPPABLE_ROLES
from app.checkpoints import raise_checkpoint

router = APIRouter(prefix="/runs", tags=["jobs"])

_TERMINAL_STATUSES = frozenset({"completed", "failed", "superseded"})


class StopJobRequest(BaseModel):
    model: str | None = None


@router.get("/{run_id}/jobs")
async def get_jobs(run_id: UUID, session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    result = await session.execute(select(Job).where(Job.run_id == run_id).order_by(Job.index))
    return result.scalars().all()


@router.post("/{run_id}/jobs/{job_index}/stop")
async def stop_job(
    run_id: UUID,
    job_index: int,
    body: StopJobRequest,
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(
        select(Job).where(Job.run_id == run_id, Job.index == job_index)
    )
    job = result.scalars().first()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.role not in STOPPABLE_ROLES:
        raise HTTPException(status_code=400, detail=f"Role '{job.role}' is not stoppable")
    if job.status in _TERMINAL_STATUSES:
        raise HTTPException(status_code=400, detail=f"Job is already in terminal status '{job.status}'")

    if job.status == "running":
        from app.main import _running_tasks, _user_stop_requested
        task = _running_tasks.get(job.id)
        if task is not None:
            _user_stop_requested.add(job.id)
            task.cancel()
        return {"status": "stopping"}

    # pending or ready — intercept before execution
    result2 = await session.execute(select(Job).where(Job.run_id == run_id))
    downstream = [
        j.index for j in result2.scalars().all()
        if job.index in (j.depends_on or []) and j.status in ("pending", "ready")
    ]
    await raise_checkpoint(
        job=job,
        checkpoint_type="user_stop",
        context_summary=(
            f"{job.role.replace('_', ' ').title()} was intercepted before execution. "
            "Approve to run as planned, change the model, or abort."
        ),
        offending_output=None,
        available_actions=["approve", "retry_with_model", "abort"],
        downstream_job_indexes=downstream,
        session=session,
    )
    return {"status": "intercepted"}
