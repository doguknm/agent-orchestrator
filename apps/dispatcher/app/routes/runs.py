from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_session
from app.models import Run

router = APIRouter(prefix="/runs", tags=["runs"])

class CreateRunRequest(BaseModel):
    task_description: str
    routing_mode: str = "manual"
    pm_model: str = "claude-haiku-4-5"
    brainstorm_enabled: bool = False

@router.post("", status_code=201)
async def create_run(body: CreateRunRequest, session: AsyncSession = Depends(get_session)):
    run = Run(**body.model_dump())
    session.add(run)
    await session.commit()
    await session.refresh(run)
    return run

@router.get("/{run_id}")
async def get_run(run_id: UUID, session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run
