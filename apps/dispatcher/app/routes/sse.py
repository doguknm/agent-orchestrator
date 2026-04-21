import asyncio
import json
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_session
from app.models import Run
from app.sse import sse_manager, format_sse

router = APIRouter(prefix="/runs", tags=["sse"])

@router.get("/{run_id}/stream")
async def stream_run(run_id: UUID, session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")

    run_id_str = str(run_id)

    async def event_generator():
        queue = await sse_manager.subscribe(run_id_str)
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield format_sse(event["event_type"], event["payload"])
                    if event["event_type"] in ("run_completed", "run_failed"):
                        break
                except asyncio.TimeoutError:
                    yield format_sse("ping", {})
        finally:
            sse_manager.unsubscribe(run_id_str, queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")

class HumanInputRequest(BaseModel):
    response: str

@router.post("/{run_id}/human_input")
async def human_input(run_id: UUID, body: HumanInputRequest,
                      session: AsyncSession = Depends(get_session)):
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    await sse_manager.publish(str(run_id), "human_input_received", {"response": body.response})
    return {"status": "ok"}
