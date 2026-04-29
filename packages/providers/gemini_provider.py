from typing import AsyncIterator, Callable, Awaitable
from providers.base import Provider, ProviderInfo, ModelInfo, TokenResult
import time
import logging

log = logging.getLogger(__name__)

class GeminiProvider(Provider):
    def __init__(self, api_key: str | None):
        self._api_key = api_key

    @property
    def info(self) -> ProviderInfo:
        return ProviderInfo(
            id="gemini",
            name="Google Gemini",
            is_configured=bool(self._api_key),
            models=[
                ModelInfo(id="gemini/gemini-2.5-pro", provider_id="gemini", display_name="Gemini 2.5 Pro", context_limit=1048576, output_limit=8192, supports_brainstorm=True, supports_json=True, cost_tier=3),
                ModelInfo(id="gemini/gemini-2.0-flash", provider_id="gemini", display_name="Gemini 2.0 Flash", context_limit=1048576, output_limit=8192, supports_brainstorm=False, supports_json=True, cost_tier=1),
            ]
        )

    async def stream(self, model: str, prompt: str, max_tokens: int, run_id: str, job_id: str, on_token: Callable[[str], Awaitable[None]]) -> TokenResult:
        import google.generativeai as genai

        log.info(f"[LLM_START ] run={run_id} job={job_id} provider=gemini model={model} prompt_chars={len(prompt)}")
        t0 = time.perf_counter()
        try:
            genai.configure(api_key=self._api_key)
            client = genai.GenerativeModel(model)
            response = await client.generate_content_async(prompt, stream=True)
            last_chunk = None
            async for chunk in response:
                if chunk.text:
                    await on_token(chunk.text)
                last_chunk = chunk
            
            try:
                input_tokens = 0
                output_tokens = 0
                if last_chunk and getattr(last_chunk, "usage_metadata", None):
                    input_tokens = last_chunk.usage_metadata.prompt_token_count or 0
                    output_tokens = last_chunk.usage_metadata.candidates_token_count or 0
                result = TokenResult(input_tokens=input_tokens, output_tokens=output_tokens)
            except Exception as exc:
                log.warning(f"[TOKEN_ERR ] run={run_id} job={job_id} gemini token count unavailable: {exc!r}")
                result = TokenResult(input_tokens=0, output_tokens=0)
            duration_ms = int((time.perf_counter() - t0) * 1000)
            log.info(f"[LLM_END   ] run={run_id} job={job_id} provider=gemini model={model} duration_ms={duration_ms} input={result.input_tokens} output={result.output_tokens}")
            return result
        except Exception as exc:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            log.error(f"[LLM_ERROR ] run={run_id} job={job_id} provider=gemini model={model} duration_ms={duration_ms} error={exc!r}")
            raise
