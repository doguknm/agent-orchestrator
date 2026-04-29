from typing import Callable, Awaitable
from providers.base import Provider, ProviderInfo, ModelInfo, TokenResult
import time
import logging

log = logging.getLogger(__name__)

class OllamaCloudProvider(Provider):
    def __init__(self, api_key: str | None, base_url: str = "https://ollama.com/v1"):
        self._api_key = api_key
        self._base_url = base_url

    @property
    def info(self) -> ProviderInfo:
        return ProviderInfo(
            id="ollama-cloud",
            name="Ollama Cloud",
            is_configured=bool(self._api_key),
            models=[
                ModelInfo(id="ollama-cloud/kimi-k2-thinking", provider_id="ollama-cloud", display_name="Kimi K2 Thinking", context_limit=131072, output_limit=8192, supports_brainstorm=True, supports_json=False, cost_tier=2),
                ModelInfo(id="ollama-cloud/qwen3-coder", provider_id="ollama-cloud", display_name="Qwen3 Coder", context_limit=131072, output_limit=8192, supports_brainstorm=False, supports_json=True, cost_tier=2),
                ModelInfo(id="ollama-cloud/mistral-large-3", provider_id="ollama-cloud", display_name="Mistral Large 3", context_limit=131072, output_limit=8192, supports_brainstorm=False, supports_json=True, cost_tier=2),
            ]
        )

    async def stream(self, model: str, prompt: str, max_tokens: int, run_id: str, job_id: str, on_token: Callable[[str], Awaitable[None]]) -> TokenResult:
        from openai import AsyncOpenAI

        log.info(f"[LLM_START ] run={run_id} job={job_id} provider=ollama-cloud model={model} prompt_chars={len(prompt)}")
        t0 = time.perf_counter()
        try:
            client = AsyncOpenAI(api_key=self._api_key, base_url=self._base_url)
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
                        result = TokenResult(input_tokens=final.usage.prompt_tokens, output_tokens=final.usage.completion_tokens)
                    else:
                        result = TokenResult(input_tokens=0, output_tokens=0)
                except Exception as exc:
                    log.warning(f"[TOKEN_ERR ] run={run_id} job={job_id} ollama-cloud token count unavailable: {exc!r}")
                    result = TokenResult(input_tokens=0, output_tokens=0)
            duration_ms = int((time.perf_counter() - t0) * 1000)
            log.info(f"[LLM_END   ] run={run_id} job={job_id} provider=ollama-cloud model={model} duration_ms={duration_ms} input={result.input_tokens} output={result.output_tokens} cache_read={result.cache_read_tokens}")
            return result
        except Exception as exc:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            log.error(f"[LLM_ERROR ] run={run_id} job={job_id} provider=ollama-cloud model={model} duration_ms={duration_ms} error={exc!r}")
            raise
