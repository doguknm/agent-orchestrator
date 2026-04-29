from typing import AsyncIterator, Callable, Awaitable
from providers.base import Provider, ProviderInfo, ModelInfo, TokenResult
import time
import logging

log = logging.getLogger(__name__)

class AnthropicProvider(Provider):
    def __init__(self, api_key: str | None):
        self._api_key = api_key

    @property
    def info(self) -> ProviderInfo:
        return ProviderInfo(
            id="anthropic",
            name="Anthropic",
            is_configured=bool(self._api_key),
            models=[
                ModelInfo(id="claude-sonnet-4-6", provider_id="anthropic", display_name="Claude 3.5 Sonnet", context_limit=200000, output_limit=4096, supports_brainstorm=True, supports_json=True, cost_tier=3),
                ModelInfo(id="claude-haiku-4-5", provider_id="anthropic", display_name="Claude 3 Haiku", context_limit=200000, output_limit=4096, supports_brainstorm=False, supports_json=True, cost_tier=1),
            ]
        )

    async def stream(self, model: str, prompt: str, max_tokens: int, run_id: str, job_id: str, on_token: Callable[[str], Awaitable[None]]) -> TokenResult:
        import anthropic

        log.info(f"[LLM_START ] run={run_id} job={job_id} provider=anthropic model={model} prompt_chars={len(prompt)}")
        t0 = time.perf_counter()
        try:
            client = anthropic.AsyncAnthropic(api_key=self._api_key)
            async with client.messages.stream(
                model=model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            ) as stream:
                async for text in stream.text_stream:
                    await on_token(text)
                try:
                    usage = stream.get_final_usage()
                    if usage:
                        cache_creation = getattr(usage, "cache_creation_input_tokens", 0) or 0
                        cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0
                        result = TokenResult(input_tokens=usage.input_tokens, output_tokens=usage.output_tokens, cache_creation_tokens=cache_creation, cache_read_tokens=cache_read)
                    else:
                        result = TokenResult(input_tokens=0, output_tokens=0)
                except Exception as exc:
                    log.warning(f"[TOKEN_ERR ] run={run_id} job={job_id} anthropic token count unavailable: {exc!r}")
                    result = TokenResult(input_tokens=0, output_tokens=0)
            duration_ms = int((time.perf_counter() - t0) * 1000)
            log.info(f"[LLM_END   ] run={run_id} job={job_id} provider=anthropic model={model} duration_ms={duration_ms} input={result.input_tokens} output={result.output_tokens} cache_creation={result.cache_creation_tokens} cache_read={result.cache_read_tokens}")
            return result
        except Exception as exc:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            log.error(f"[LLM_ERROR ] run={run_id} job={job_id} provider=anthropic model={model} duration_ms={duration_ms} error={exc!r}")
            raise
