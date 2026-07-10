from uuid import UUID
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_session
from app.checkpoints import (
    resolve_checkpoint_approve,
    resolve_checkpoint_retry,
    resolve_checkpoint_abort,
)

router = APIRouter(prefix="/runs", tags=["checkpoints"])


class RetryCheckpointRequest(BaseModel):
    model: str | None = None  # required for retry_with_model action, optional otherwise


@router.post("/{run_id}/checkpoint/{job_index}/approve", status_code=200)
async def approve_checkpoint(
    run_id: UUID,
    job_index: int,
    session: AsyncSession = Depends(get_session),
):
    await resolve_checkpoint_approve(run_id, job_index, session)
    return {"status": "resumed"}


@router.post("/{run_id}/checkpoint/{job_index}/retry", status_code=200)
async def retry_checkpoint(
    run_id: UUID,
    job_index: int,
    body: RetryCheckpointRequest = RetryCheckpointRequest(),
    session: AsyncSession = Depends(get_session),
):
    await resolve_checkpoint_retry(run_id, job_index, body.model, session)
    return {"status": "retrying"}


@router.post("/{run_id}/checkpoint/{job_index}/abort", status_code=200)
async def abort_checkpoint(
    run_id: UUID,
    job_index: int,
    session: AsyncSession = Depends(get_session),
):
    await resolve_checkpoint_abort(run_id, job_index, session)
    return {"status": "aborted"}
