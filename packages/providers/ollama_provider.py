from typing import AsyncIterator, Callable, Awaitable
from providers.base import Provider, ProviderInfo, ModelInfo, TokenResult
import time
import logging

log = logging.getLogger(__name__)

class OllamaProvider(Provider):
    def __init__(self, base_url: str):
        self._base_url = base_url

    @property
    def info(self) -> ProviderInfo:
        return ProviderInfo(
            id="ollama",
            name="Ollama (Local)",
            is_configured=True,  # No API key, just needs to be running
            models=[
                ModelInfo(id="ollama/qwen2.5:14b", provider_id="ollama", display_name="Qwen 2.5 14B", context_limit=32768, output_limit=4096, supports_brainstorm=True, supports_json=True, cost_tier=2),
                ModelInfo(id="ollama/llama3.1:8b", provider_id="ollama", display_name="Llama 3.1 8B", context_limit=8192, output_limit=4096, supports_brainstorm=False, supports_json=True, cost_tier=1),
            ]
        )

    async def stream(self, model: str, prompt: str, max_tokens: int, run_id: str, job_id: str, on_token: Callable[[str], Awaitable[None]]) -> TokenResult:
        import ollama

        log.info(f"[LLM_START ] run={run_id} job={job_id} provider=ollama model={model} prompt_chars={len(prompt)}")
        t0 = time.perf_counter()
        try:
            client = ollama.AsyncClient(host=self._base_url)
            result = TokenResult(input_tokens=0, output_tokens=0)
            async for chunk in await client.generate(model=model, prompt=prompt, stream=True):
                if chunk.get("response"):
                    await on_token(chunk["response"])
                try:
                    if chunk.get("done"):
                        prompt_eval_count = chunk.get("prompt_eval_count", 0) or 0
                        eval_count = chunk.get("eval_count", 0) or 0
                        result = TokenResult(input_tokens=prompt_eval_count, output_tokens=eval_count)
                except Exception as exc:
                    log.warning(f"[TOKEN_ERR ] run={run_id} job={job_id} ollama token count unavailable: {exc!r}")
            duration_ms = int((time.perf_counter() - t0) * 1000)
            log.info(f"[LLM_END   ] run={run_id} job={job_id} provider=ollama model={model} duration_ms={duration_ms} input={result.input_tokens} output={result.output_tokens}")
            return result
        except Exception as exc:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            log.error(f"[LLM_ERROR ] run={run_id} job={job_id} provider=ollama model={model} duration_ms={duration_ms} error={exc!r}")
            raise
