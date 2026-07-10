import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_session
from app.models import AppSetting
from app.config import settings
from app.log_setup import log

router = APIRouter(prefix="/token-inspector", tags=["token-inspector"])

@router.get("/history")
async def get_history():
    return RedirectResponse(url="http://localhost:8100", status_code=302)


@router.get("/routing-recommendations")
async def get_routing_recommendations():
    if settings.tokeninspector_url is None:
        return []
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{settings.tokeninspector_url}/api/analytics/routing-recommendations",
                params={"project": "myprojectteam"},
            )
            response.raise_for_status()
            return response.json()
    except Exception as e:
        log.warning(f"Failed to fetch token-inspector routing recommendations: {e}")
        return []


class TokenLimit(BaseModel):
    model: str
    max_tokens: int | None

@router.get("/limits")
async def get_limits(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(AppSetting).where(AppSetting.key.like("max_tokens_%")))
    limits = {row.key.replace("max_tokens_", "").replace("_", "/"): int(row.value) for row in result.scalars().all()}
    # In a real implementation, this would also merge defaults from ModelInfo
    return {"limits": [{"model": k, "max_tokens": v, "is_default": False} for k, v in limits.items()]}


@router.post("/limits")
async def save_limit(limit: TokenLimit, session: AsyncSession = Depends(get_session)):
    key = f"max_tokens_{limit.model.replace('/', '_').replace(':', '_')}"
    existing = await session.get(AppSetting, key)
    if limit.max_tokens is not None:
        if existing:
            existing.value = str(limit.max_tokens)
            session.add(existing)
        else:
            session.add(AppSetting(key=key, value=str(limit.max_tokens)))
    elif existing:
        await session.delete(existing)
    await session.commit()
    return {"ok": True}
