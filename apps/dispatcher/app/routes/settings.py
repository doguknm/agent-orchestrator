from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import AsyncSessionLocal
from app.models import AppSetting
from providers.registry import build_registry

router = APIRouter(tags=["settings"])

PROVIDER_KEY_MAP: dict[str, str] = {
    "anthropic":    "anthropic_api_key",
    "openai":       "openai_api_key",
    "gemini":       "gemini_api_key",
    "ollama":       "ollama_base_url",
    "deepseek":     "deepseek_api_key",
    "ollama-cloud": "ollama_cloud_api_key",
}


async def get_session():
    async with AsyncSessionLocal() as session:
        yield session


async def _load_db_settings(session: AsyncSession) -> dict[str, str]:
    result = await session.execute(select(AppSetting))
    return {row.key: row.value for row in result.scalars().all()}


async def _build_effective_settings(session: AsyncSession) -> Any:
    db = await _load_db_settings(session)
    return SimpleNamespace(
        openai_api_key       = db.get("openai_api_key")       or settings.openai_api_key,
        anthropic_api_key    = db.get("anthropic_api_key")    or settings.anthropic_api_key,
        gemini_api_key       = db.get("gemini_api_key")       or settings.gemini_api_key,
        ollama_base_url      = db.get("ollama_base_url")      or settings.ollama_base_url,
        deepseek_api_key     = db.get("deepseek_api_key")     or settings.deepseek_api_key,
        deepseek_base_url    = db.get("deepseek_base_url")    or settings.deepseek_base_url,
        ollama_cloud_api_key = db.get("ollama_cloud_api_key") or settings.ollama_cloud_api_key,
        ollama_cloud_base_url= db.get("ollama_cloud_base_url")or settings.ollama_cloud_base_url,
    )


@router.get("/settings/api-keys")
async def get_api_keys(session: AsyncSession = Depends(get_session)):
    db_settings = await _load_db_settings(session)
    result = []
    for provider_id, key_name in PROVIDER_KEY_MAP.items():
        value = db_settings.get(key_name) or getattr(settings, key_name, "")
        is_set = bool(value)
        if is_set:
            preview = (value[:8] + "****") if len(value) > 8 else "****"
        else:
            preview = ""
        result.append({
            "provider_id": provider_id,
            "key_name": key_name,
            "is_set": is_set,
            "preview": preview,
        })
    return {"api_keys": result}


class SaveApiKeyRequest(BaseModel):
    provider_id: str
    value: str


@router.post("/settings/api-keys")
async def save_api_key(
    body: SaveApiKeyRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    key_name = PROVIDER_KEY_MAP.get(body.provider_id)
    if not key_name:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {body.provider_id}")

    existing = await session.get(AppSetting, key_name)
    if body.value:
        if existing:
            existing.value = body.value
            existing.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
            session.add(existing)
        else:
            session.add(AppSetting(key=key_name, value=body.value))
    else:
        # Empty value = clear the override (fall back to env var)
        if existing:
            await session.delete(existing)

    await session.commit()

    effective = await _build_effective_settings(session)
    request.app.state.provider_registry = build_registry(effective)

    return {"ok": True}


@router.get("/settings")
async def get_settings(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(AppSetting))
    return {row.key: row.value for row in result.scalars().all()}


class SaveSettingRequest(BaseModel):
    key: str
    value: str | None = None


@router.post("/settings")
async def save_setting(
    body: SaveSettingRequest,
    session: AsyncSession = Depends(get_session),
):
    existing = await session.get(AppSetting, body.key)
    if body.value is not None:
        if existing:
            existing.value = body.value
            existing.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
            session.add(existing)
        else:
            session.add(AppSetting(key=body.key, value=body.value))
    else:
        if existing:
            await session.delete(existing)
    await session.commit()
    return {"ok": True}
