from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_session
from app.models import Job, Run

router = APIRouter(prefix="/runs", tags=["jobs"])

@router.get("/{run_id}/jobs")
async def get_jobs(run_id: UUID, session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    result = await session.execute(select(Job).where(Job.run_id == run_id).order_by(Job.index))
    return result.scalars().all()
