import json
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Job, Run, SSEEvent
from app.sse import sse_manager
from prompts.prompt_builder import build_prompt

log = logging.getLogger(__name__)

def build_input_context(all_jobs: list, depends_on: list[int]) -> dict[str, Any]:
    index_map = {j.index: j for j in all_jobs}
    return {
        f"job_{idx}": index_map[idx].output
        for idx in depends_on
        if idx in index_map and index_map[idx].output is not None
    }

def pick_llm_client(model: str) -> dict[str, Any]:
    if model.startswith("claude-"):
        return {"provider": "anthropic", "model": model}
    if model.startswith("ollama/"):
        return {"provider": "ollama", "model": model.removeprefix("ollama/")}
    raise ValueError(f"Unknown model: {model}")

async def _call_anthropic(model: str, prompt: str, run_id: str, job_id: str) -> str:
    import anthropic
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    full_text = ""
    async with client.messages.stream(
        model=model,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        async for text in stream.text_stream:
            full_text += text
            await sse_manager.publish(run_id, "job_token", {"job_id": job_id, "token": text})
    return full_text

async def _call_ollama(model: str, prompt: str, run_id: str, job_id: str) -> str:
    import ollama
    client = ollama.AsyncClient(host=settings.ollama_base_url)
    full_text = ""
    async for chunk in await client.generate(model=model, prompt=prompt, stream=True):
        token = chunk.get("response", "")
        full_text += token
        await sse_manager.publish(run_id, "job_token", {"job_id": job_id, "token": token})
    return full_text

async def execute_job(job_id: UUID, session: AsyncSession) -> None:
    job: Job = await session.get(Job, job_id)
    if job is None:
        return
    run: Run = await session.get(Run, job.run_id)
    run_id_str = str(job.run_id)
    job_id_str = str(job.id)

    await sse_manager.publish(run_id_str, "job_started", {
        "job_id": job_id_str, "role": job.role, "model": job.model
    })

    try:
        import os
        agent_path = os.path.join(settings.agents_dir, f"{job.role.replace('_', '-')}.md")
        ctx_json = json.dumps(job.input_context or {}, indent=2)
        prompt = build_prompt(agent_path, task_description=job.description,
                              dependencies_output=ctx_json)

        client_info = pick_llm_client(job.model)
        if client_info["provider"] == "anthropic":
            raw = await _call_anthropic(client_info["model"], prompt, run_id_str, job_id_str)
        else:
            raw = await _call_ollama(client_info["model"], prompt, run_id_str, job_id_str)

        try:
            output = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
        except (ValueError, json.JSONDecodeError):
            output = {"type": "raw", "content": raw}

        job.output = output
        job.status = "completed"
        job.completed_at = datetime.now(timezone.utc)
        session.add(job)

        evt = SSEEvent(run_id=job.run_id, job_id=job.id,
                       event_type="job_completed", payload={"job_id": job_id_str})
        session.add(evt)
        await session.commit()
        await sse_manager.publish(run_id_str, "job_completed", {"job_id": job_id_str})

    except Exception as exc:
        log.exception("Job %s failed", job_id_str)
        job.status = "failed"
        job.completed_at = datetime.now(timezone.utc)
        session.add(job)
        evt = SSEEvent(run_id=job.run_id, job_id=job.id, event_type="job_failed",
                       payload={"job_id": job_id_str, "error": str(exc)})
        session.add(evt)
        await session.commit()
        await sse_manager.publish(run_id_str, "job_failed",
                                  {"job_id": job_id_str, "error": str(exc)})
