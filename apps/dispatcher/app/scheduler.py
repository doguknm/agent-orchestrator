import asyncio
from uuid import UUID
from sqlalchemy import text
from sqlmodel import select, Session
from app.log_setup import log
from app.models import Job
from app.config import settings


def mark_jobs_ready(session: Session, run_id: UUID) -> int:
    jobs: list[Job] = session.exec(select(Job).where(Job.run_id == run_id)).all()
    completed_indexes = {j.index for j in jobs if j.status == "completed"}
    changed = 0
    for job in jobs:
        if job.status != "pending":
            continue
        if all(dep in completed_indexes for dep in job.depends_on):
            job.status = "ready"
            changed += 1

    if changed:
        log.info(f"[SCHEDULER ] run={run_id} promoted {changed} job(s) to ready")
    return changed


async def scheduler_loop(engine, dispatcher_fn) -> None:
    while True:
        try:
            async with engine.begin() as conn:
                result = await conn.execute(
                    text("""
                        SELECT id FROM jobs
                        WHERE status = 'ready'
                        ORDER BY id
                        LIMIT :limit
                        FOR UPDATE SKIP LOCKED
                    """),
                    {"limit": settings.max_concurrent_jobs},
                )
                job_ids = [row[0] for row in result.fetchall()]

                if job_ids:
                    await conn.execute(
                        text("UPDATE jobs SET status='running', started_at=NOW() WHERE id = ANY(:ids)"),
                        {"ids": job_ids},
                    )

            if job_ids:
                log.info(f"[SCHEDULER ] dispatching {len(job_ids)} job(s): {[str(j) for j in job_ids]}")
                for job_id in job_ids:
                    asyncio.create_task(dispatcher_fn(job_id))

        except Exception as exc:
            log.error(f"[SCHEDULER ] loop error: {exc!r}")

        await asyncio.sleep(settings.scheduler_interval_seconds)
