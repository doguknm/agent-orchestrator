from typing import AsyncIterator, Callable, Awaitable
from providers.base import Provider, ProviderInfo, ModelInfo, TokenResult
import time
import logging

log = logging.getLogger(__name__)

class OpenAIProvider(Provider):
    def __init__(self, api_key: str | None):
        self._api_key = api_key

    @property
    def info(self) -> ProviderInfo:
        return ProviderInfo(
            id="openai",
            name="OpenAI",
            is_configured=bool(self._api_key),
            models=[
                ModelInfo(id="openai/gpt-4o", provider_id="openai", display_name="GPT-4o", context_limit=128000, output_limit=4096, supports_brainstorm=True, supports_json=True, cost_tier=3),
                ModelInfo(id="openai/gpt-4o-mini", provider_id="openai", display_name="GPT-4o mini", context_limit=128000, output_limit=4096, supports_brainstorm=False, supports_json=True, cost_tier=1),
            ]
        )

    async def stream(self, model: str, prompt: str, max_tokens: int, run_id: str, job_id: str, on_token: Callable[[str], Awaitable[None]]) -> TokenResult:
        from openai import AsyncOpenAI

        log.info(f"[LLM_START ] run={run_id} job={job_id} provider=openai model={model} prompt_chars={len(prompt)}")
        t0 = time.perf_counter()
        try:
            client = AsyncOpenAI(api_key=self._api_key)
            async with client.chat.completions.stream(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens,
            ) as stream:
                async for text in stream.text_stream:
                    await on_token(text)
                try:
                    final = await stream.get_final_completion()
                    if final.usage:
                        details = getattr(final.usage, "prompt_tokens_details", None)
                        cache_read = getattr(details, "cached_tokens", 0) or 0 if details else 0
                        result = TokenResult(input_tokens=final.usage.prompt_tokens, output_tokens=final.usage.completion_tokens, cache_read_tokens=cache_read)
                    else:
                        result = TokenResult(input_tokens=0, output_tokens=0)
                except Exception as exc:
                    log.warning(f"[TOKEN_ERR ] run={run_id} job={job_id} openai token count unavailable: {exc!r}")
                    result = TokenResult(input_tokens=0, output_tokens=0)
            duration_ms = int((time.perf_counter() - t0) * 1000)
            log.info(f"[LLM_END   ] run={run_id} job={job_id} provider=openai model={model} duration_ms={duration_ms} input={result.input_tokens} output={result.output_tokens} cache_read={result.cache_read_tokens}")
            return result
        except Exception as exc:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            log.error(f"[LLM_ERROR ] run={run_id} job={job_id} provider=openai model={model} duration_ms={duration_ms} error={exc!r}")
            raise
