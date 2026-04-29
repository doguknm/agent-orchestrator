from __future__ import annotations
from dataclasses import dataclass, field
from typing import Protocol, AsyncIterator, Callable, Awaitable

@dataclass
class TokenResult:
    input_tokens: int
    output_tokens: int
    cache_creation_tokens: int = 0
    cache_read_tokens: int = 0

@dataclass
class ModelInfo:
    id: str
    provider_id: str
    display_name: str
    context_limit: int
    output_limit: int
    supports_brainstorm: bool
    supports_json: bool
    cost_tier: int

@dataclass
class ProviderInfo:
    id: str
    name: str
    is_configured: bool
    models: list[ModelInfo]

class Provider(Protocol):
    @property
    def info(self) -> ProviderInfo: ...
    async def stream(
        self,
        model: str,
        prompt: str,
        max_tokens: int,
        run_id: str,
        job_id: str,
        on_token: Callable[[str], Awaitable[None]],
    ) -> TokenResult: ...

class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, Provider] = {}

    def register(self, provider: Provider) -> None:
        self._providers[provider.info.id] = provider

    def get(self, provider_id: str) -> Provider:
        if provider_id not in self._providers:
            raise ValueError(f"Unknown provider: {provider_id}")
        return self._providers[provider_id]

    def get_for_model(self, model_str: str) -> tuple[Provider, str]:
        if model_str.startswith("claude-"):
            return self.get("anthropic"), model_str
        
        parts = model_str.split("/", 1)
        if len(parts) != 2:
            raise ValueError(f"Invalid model string: {model_str}")
        
        provider_id, model_id = parts
        return self.get(provider_id), model_id

    def list_all(self) -> list[ProviderInfo]:
        return [p.info for p in self._providers.values()]

    def list_configured(self) -> list[ProviderInfo]:
        return [p.info for p in self._providers.values() if p.info.is_configured]
