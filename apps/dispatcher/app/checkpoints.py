"""
Checkpoint helpers — raise and resolve human-in-the-loop pause points.

All public functions are non-blocking by design:
  - raise_checkpoint wraps everything in try/except (same pattern as
    _handle_inspector_completion) so a bug here never silently kills a run.
  - resolve_* functions are called from HTTP routes; callers handle HTTPException.

Log tags used here: [CHECKPOINT] [RETRY     ] [SUPERSEDE ]
"""
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.log_setup import log
from app.models import Job, Run
from app.sse import sse_manager


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# raise_checkpoint
# ---------------------------------------------------------------------------

async def raise_checkpoint(
    job: Job,
    checkpoint_type: str,
    context_summary: str,
    offending_output: dict | None,
    available_actions: list[str],
    downstream_job_indexes: list[int],
    session: AsyncSession,
) -> None:
    """Pause the run and emit a checkpoint_required SSE event.

    Non-blocking: all errors are caught, logged, and swallowed.
    The run may stay in 'running' if this fails — PR3 watchdog will catch that.
    """
    try:
        run = await session.get(Run, job.run_id)
        if run is None:
            return

        run.status = "awaiting_checkpoint"
        job.checkpoint_reason = checkpoint_type
        session.add(run)
        session.add(job)
        await session.commit()

        run_id_str = str(job.run_id)
        await sse_manager.publish(run_id_str, "checkpoint_required", {
            "run_id": run_id_str,
            "job_id": str(job.id),
            "job_index": job.index,
            "role": job.role,
            "checkpoint_type": checkpoint_type,
            "context_summary": context_summary,
            "offending_output": offending_output,
            "available_actions": available_actions,
            "downstream_job_indexes": downstream_job_indexes,
        })
        log.info(
            f"[CHECKPOINT] run={run_id_str} job={str(job.id)[:8]} "
            f"role={job.role} type={checkpoint_type} "
            f"actions={available_actions} downstream={downstream_job_indexes}"
        )
    except Exception as exc:
        log.warning(
            f"[CHECKPOINT] raise_checkpoint failed — run may stay stuck: {exc!r}"
        )


# ---------------------------------------------------------------------------
# resolve helpers (called from HTTP routes)
# ---------------------------------------------------------------------------

async def resolve_checkpoint_approve(
    run_id: UUID,
    job_index: int,
    session: AsyncSession,
) -> None:
    """Mark checkpoint resolved and resume downstream pipeline."""
    run, job = await _load_checkpoint(run_id, job_index, session)

    job.checkpoint_reason = None
    run.status = "running"
    session.add(job)
    session.add(run)
    await session.commit()

    # Resume the pipeline — promote any now-unblocked jobs.
    from app.dispatcher import _inject_input_contexts, _promote_ready_jobs, _maybe_complete_run
    run_id_str = str(run_id)
    await _inject_input_contexts(run_id, session)
    await _promote_ready_jobs(run_id, session, run_id_str)
    await _maybe_complete_run(run_id, session, run_id_str)

    log.info(
        f"[CHECKPOINT] approved run={run_id_str} job_index={job_index} "
        f"role={job.role} — pipeline resumed"
    )


async def resolve_checkpoint_retry(
    run_id: UUID,
    job_index: int,
    model_override: str | None,
    session: AsyncSession,
) -> None:
    """Supersede the paused job and create a fresh replacement."""
    run, old_job = await _load_checkpoint(run_id, job_index, session)

    # Determine the index for the new job (max + 1)
    result = await session.execute(select(Job).where(Job.run_id == run_id))
    all_jobs = result.scalars().all()
    new_index = max(j.index for j in all_jobs) + 1

    new_job = Job(
        run_id=run_id,
        index=new_index,
        role=old_job.role,
        model=model_override or old_job.model,
        description=old_job.description,
        depends_on=old_job.depends_on,
        complexity=old_job.complexity,
        estimated_tokens=old_job.estimated_tokens,
        revision_count=old_job.revision_count,
        retry_of=old_job.id,
        # input_context left None — _inject_input_contexts will refill it
        status="pending" if old_job.depends_on else "ready",
    )
    session.add(new_job)
    await session.flush()  # populate new_job.id

    # Mark old job superseded
    old_job.status = "superseded"
    old_job.superseded_by = new_job.id
    old_job.checkpoint_reason = None
    run.status = "running"
    session.add(old_job)
    session.add(run)
    await session.commit()

    run_id_str = str(run_id)
    log.info(
        f"[SUPERSEDE ] run={run_id_str} old_job={str(old_job.id)[:8]} "
        f"index={job_index} → superseded_by new index={new_index}"
    )
    log.info(
        f"[RETRY     ] run={run_id_str} new_job={str(new_job.id)[:8]} "
        f"role={new_job.role} model={new_job.model} retry_of={str(old_job.id)[:8]}"
    )

    from app.dispatcher import _inject_input_contexts, _promote_ready_jobs
    await _inject_input_contexts(run_id, session)
    await _promote_ready_jobs(run_id, session, run_id_str)


async def resolve_checkpoint_abort(
    run_id: UUID,
    job_index: int,
    session: AsyncSession,
) -> None:
    """Abort the run immediately."""
    run, job = await _load_checkpoint(run_id, job_index, session)

    run.status = "failed"
    run.completed_at = _now()
    job.checkpoint_reason = None
    session.add(run)
    session.add(job)
    await session.commit()

    run_id_str = str(run_id)
    await sse_manager.publish(run_id_str, "run_failed", {
        "error": f"Aborted at checkpoint: {job.role} ({job.checkpoint_reason or 'user request'})"
    })
    log.info(
        f"[CHECKPOINT] aborted run={run_id_str} job_index={job_index} role={job.role}"
    )


# ---------------------------------------------------------------------------
# Internal helper
# ---------------------------------------------------------------------------

async def _load_checkpoint(
    run_id: UUID,
    job_index: int,
    session: AsyncSession,
) -> tuple[Run, Job]:
    """Load and validate run + job for a checkpoint resolution. Raises ValueError on misuse."""
    from fastapi import HTTPException

    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status != "awaiting_checkpoint":
        raise HTTPException(
            status_code=409,
            detail=f"Run is not awaiting a checkpoint (status={run.status})"
        )

    result = await session.execute(
        select(Job).where(Job.run_id == run_id, Job.index == job_index)
    )
    job = result.scalars().first()
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job index {job_index} not found")
    if not job.checkpoint_reason:
        raise HTTPException(
            status_code=409,
            detail=f"Job index {job_index} is not at a checkpoint"
        )

    return run, job
