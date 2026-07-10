from fastapi import APIRouter, Request
from dataclasses import asdict

from providers.base import ProviderRegistry

router = APIRouter(prefix="/providers", tags=["providers"])

@router.get("")
async def list_providers(request: Request):
    registry: ProviderRegistry = request.state.provider_registry
    providers_info = [asdict(p) for p in registry.list_all()]
    return {"providers": providers_info}
