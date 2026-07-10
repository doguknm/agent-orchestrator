# Token Inspector — Implementation Plan

---

## Implementation Progress

| Step | Status | File(s) changed |
|---|---|---|
| **Phase 1A** — `TokenUsage` model | ✅ Done | `apps/dispatcher/app/models.py` |
| **Phase 1B** — `actual_tokens` on `Job` | ✅ Done | `apps/dispatcher/app/models.py` |
| **Phase 1C** — Alembic migrations 005 + 006 | ✅ Done | `alembic/versions/005_...py`, `006_...py` |
| **Phase 2A** — `base.py` Protocol update | ✅ Done | `packages/providers/base.py` |
| **Phase 2B** — OpenAI provider | ✅ Done | `packages/providers/openai_provider.py` |
| **Phase 2C** — Anthropic provider | ✅ Done | `packages/providers/anthropic_provider.py` |
| **Phase 2D** — Gemini provider | ✅ Done | `packages/providers/gemini_provider.py` |
| **Phase 2E** — Ollama provider | ✅ Done | `packages/providers/ollama_provider.py` |
| **Phase 2F** — `attempt_stream()` in dispatcher | ✅ Done | `apps/dispatcher/app/dispatcher.py` |
| **Phase 3A** — `_record_token_usage()` | ✅ Done | `apps/dispatcher/app/dispatcher.py` |
| **Phase 3B** — warning guard | ✅ Done | `apps/dispatcher/app/dispatcher.py` |
| **Phase 4A** — `token-inspector.md` agent file | ✅ Done | `packages/agents/token-inspector.md` |
| **Phase 4F** — `_inject_token_inspector()` + helpers | ✅ Done | `apps/dispatcher/app/dispatcher.py` |
| **Phase 5** — API routes + `main.py` registration | ✅ Done | `apps/dispatcher/app/routes/token_inspector.py`, `main.py` |
| **Phase 6A** — "Token Inspector" settings tab | ✅ Done | `apps/frontend/src/app/settings/page.tsx` |
| **Phase 6B** — `TokenLimits.tsx` component | ✅ Done | `apps/frontend/src/components/settings/TokenLimits.tsx` |
| **Phase 6C** — `TokenHistory.tsx` component | ✅ Done | `apps/frontend/src/components/settings/TokenHistory.tsx` |
| **Phase 6D** — `types.ts` additions | ✅ Done | `apps/frontend/src/lib/types.ts` |
| **Phase 6E** — `api.ts` additions | ✅ Done | `apps/frontend/src/lib/api.ts` |
| **Phase 6F** — `RunView.tsx` + `JobCard.tsx` warning display | ✅ Done | `apps/frontend/src/components/RunView.tsx`, `JobCard.tsx` |
| **Phase 7** — Planner prompt update | ✅ Done | `packages/agents/planner.md` |
| **Build verification** | ✅ Done | frontend `npm run build` — clean |

### Resume point
All phases complete. `TokenHistory.tsx` was fixed during build verification: replaced shadcn `Table` import (not present in this project) with inline HTML table using Tailwind, matching the project's existing pattern.

---

## What This Delivers

1. **Token recording** — after every job completes, actual token counts from provider API responses are stored in a new `token_usage` table linked to `role`, `model`, and `complexity`
2. **`token_inspector` agent** — LLM agent auto-injected after the planner; estimates real token budget for the planned DAG using historical averages (static baseline when no history exists); warns if any job exceeds the user's per-model max
3. **Dispatcher warning guard** — before starting a job, emits `job_token_warning` SSE event when estimated tokens exceed the user's configured limit (non-blocking)
4. **Settings UI** — new "Token Inspector" tab on the settings page: per-model max limits (editable) and historical usage table (read-only)

---

## Architecture

| Concern | Type | Lives in |
|---|---|---|
| Recording actual tokens after each job | Dispatcher code only | `dispatcher.py`, `models.py` |
| Analysing history + forecasting budget | LLM agent | `packages/agents/token-inspector.md` |
| Enforcing per-model max limits (warn-only) | Dispatcher guard | `dispatcher.py` |
| Provider token count capture | Provider layer change | `packages/providers/*.py`, `base.py` |
| UI: limits config + history display | Frontend | `settings/` components |
| API: limits CRUD + history read | Backend route | `routes/token_inspector.py` |

---

## Resilience & Logging Policy

**The token inspector is an advisory feature. Nothing in it must ever block the pipeline.**

Every operation in the token inspector layer — recording, injection, querying, warning — wraps in `try/except`. On any error: log at `WARNING` or `ERROR` level and continue. The job, the run, and the user-facing experience are unaffected by token inspector failures.

### Core rule

```python
# Every token inspector operation follows this pattern:
try:
    await token_inspector_operation(...)
except Exception as exc:
    log.warning(f"[TOKEN_ERR ] <context> — skipping: {exc!r}")
    # fall through, never re-raise
```

### Log tags

| Tag | Level | When |
|---|---|---|
| `[TOKEN_REC ]` | `INFO` | Successful token usage record written |
| `[TOKEN_WARN]` | `WARNING` | Job estimated tokens exceeds configured model max |
| `[TOKEN_INJ ]` | `INFO` | token_inspector job successfully injected into DAG |
| `[TOKEN_ERR ]` | `WARNING` | Any token inspector operation failed and was skipped |

### Failure modes and their fallback behaviour

| Failure | Fallback |
|---|---|
| Provider returns no token count (API change, None field) | `actual_tokens = 0`, log `[TOKEN_ERR ]`, continue |
| `_record_token_usage()` DB write fails | Log `[TOKEN_ERR ]`, job still marks `completed` normally |
| Warning guard DB read fails | Log `[TOKEN_ERR ]`, skip the check, job starts normally |
| `_query_token_averages()` query fails | Log `[TOKEN_ERR ]`, pass empty dict to inspector (baseline-only mode) |
| `_query_model_limits()` query fails | Log `[TOKEN_ERR ]`, pass empty dict (no limits enforced) |
| `_inject_token_inspector()` fails entirely | Log `[TOKEN_ERR ]`, pipeline continues without inspector |
| token_inspector job output is invalid JSON or wrong schema | Dispatcher logs `[TOKEN_ERR ]`, treats as raw output, pipeline continues |
| token_inspector job itself fails (LLM error) | Standard `job_failed` SSE event, pipeline continues — it is NOT in `depends_on` of any real agent |

### What token inspector must never do

- Re-raise an exception from a recording or injection operation
- Set a job's status to `failed` due to a token recording error
- Block a job from starting because the warning guard failed
- Block plan review because the inspector job failed (in auto-route: if inspector fails, emit `planner_review` with the raw planner output and no budget report)

---

## Phase 1 — Data Layer

### 1A. `TokenUsage` model — add to `apps/dispatcher/app/models.py`

```python
class TokenUsage(SQLModel, table=True):
    __tablename__ = "token_usage"
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    job_id: UUID = Field(foreign_key="jobs.id", index=True)
    run_id: UUID = Field(foreign_key="runs.id", index=True)
    role: str                     # e.g. "backend_developer"
    model: str                    # e.g. "gemini/gemini-2.5-pro"
    complexity: int | None        # 1-5, from planner
    estimated_tokens: int | None  # planner's estimate
    actual_tokens: int            # real count from provider API
    recorded_at: datetime = Field(default_factory=_now)
```

Indexes: `ix_token_usage_run_id` on `(run_id)`, `ix_token_usage_role_model_complexity` composite on `(role, model, complexity)`.

### 1B. Add `actual_tokens` to `Job` model

```python
# In the Job class, add:
actual_tokens: int | None = None
```

### 1C. Alembic migrations

- **`005_add_token_usage_table.py`** — creates `token_usage` table + two indexes
- **`006_add_actual_tokens_to_jobs.py`** — adds `actual_tokens INTEGER` nullable to `jobs`

Both follow the existing `004_add_revision_count_to_jobs.py` pattern exactly.

---

## Phase 2 — Provider Layer Changes

### The core problem

All four `stream()` methods are **async generators** (they use `yield`). In Python, async generators cannot return a value — `return actual_tokens` is a `SyntaxError`. The current `Provider` Protocol in `base.py` declares `stream()` as returning `AsyncIterator[str]`, which cannot carry token counts back to the caller.

### The solution: callback pattern

Change `stream()` from an async generator to a **regular coroutine** that accepts an `on_token` async callback and returns `int` (actual token count). SSE publishing still happens token-by-token via the callback — no change in user-visible behaviour.

### Resilience rule for all providers

Token count extraction (reading `usage` fields) is wrapped in `try/except` and returns `0` on failure. **The provider never suppresses the primary streaming exception** — only the token count extraction is silenced. If streaming itself fails, it still raises normally so the dispatcher's fallback chain can activate.

### 2A. `packages/providers/base.py` — Protocol update

```python
from typing import Protocol, Callable, Awaitable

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
    ) -> int: ...
    # Returns actual output token count from the provider API response.
    # Returns 0 if the count cannot be read — never raises for this reason.
```

### 2B. `packages/providers/openai_provider.py`

```python
async def stream(self, model, prompt, max_tokens, run_id, job_id, on_token) -> int:
    from openai import AsyncOpenAI
    t0 = time.perf_counter()
    log.info(f"[LLM_START ] run={run_id} job={job_id} provider=openai model={model} prompt_chars={len(prompt)}")
    try:
        client = AsyncOpenAI(api_key=self._api_key)
        async with client.chat.completions.stream(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
        ) as stream:
            async for text in stream.text_stream:
                await on_token(text)
            # Token count extraction — silenced on failure, streaming already succeeded
            try:
                final = await stream.get_final_completion()
                actual_tokens = final.usage.completion_tokens if final.usage else 0
            except Exception as exc:
                log.warning(f"[TOKEN_ERR ] run={run_id} job={job_id} openai token count unavailable: {exc!r}")
                actual_tokens = 0
        duration_ms = int((time.perf_counter() - t0) * 1000)
        log.info(f"[LLM_END   ] run={run_id} job={job_id} provider=openai model={model} duration_ms={duration_ms} actual_tokens={actual_tokens}")
        return actual_tokens
    except Exception as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        log.error(f"[LLM_ERROR ] run={run_id} job={job_id} provider=openai model={model} duration_ms={duration_ms} error={exc!r}")
        raise  # streaming failure propagates normally
```

### 2C. `packages/providers/anthropic_provider.py`

```python
async def stream(self, model, prompt, max_tokens, run_id, job_id, on_token) -> int:
    import anthropic
    t0 = time.perf_counter()
    log.info(f"[LLM_START ] run={run_id} job={job_id} provider=anthropic model={model} prompt_chars={len(prompt)}")
    try:
        client = anthropic.AsyncAnthropic(api_key=self._api_key)
        async with client.messages.stream(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            async for text in stream.text_stream:
                await on_token(text)
            # get_final_usage() is synchronous — returns cached data after stream completes
            try:
                usage = stream.get_final_usage()
                actual_tokens = usage.output_tokens if usage else 0
            except Exception as exc:
                log.warning(f"[TOKEN_ERR ] run={run_id} job={job_id} anthropic token count unavailable: {exc!r}")
                actual_tokens = 0
        duration_ms = int((time.perf_counter() - t0) * 1000)
        log.info(f"[LLM_END   ] run={run_id} job={job_id} provider=anthropic model={model} duration_ms={duration_ms} actual_tokens={actual_tokens}")
        return actual_tokens
    except Exception as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        log.error(f"[LLM_ERROR ] run={run_id} job={job_id} provider=anthropic model={model} duration_ms={duration_ms} error={exc!r}")
        raise
```

### 2D. `packages/providers/gemini_provider.py`

The Gemini SDK (`google.generativeai`) puts `usage_metadata` on chunks, populated only on the last chunk. Track `last_chunk` and read after iteration.

```python
async def stream(self, model, prompt, max_tokens, run_id, job_id, on_token) -> int:
    import google.generativeai as genai
    t0 = time.perf_counter()
    log.info(f"[LLM_START ] run={run_id} job={job_id} provider=gemini model={model} prompt_chars={len(prompt)}")
    try:
        genai.configure(api_key=self._api_key)
        client = genai.GenerativeModel(model)
        response = await client.generate_content_async(prompt, stream=True)
        last_chunk = None
        async for chunk in response:
            if chunk.text:
                await on_token(chunk.text)
            last_chunk = chunk
        # Token count extraction — silenced on failure
        try:
            actual_tokens = 0
            if last_chunk and getattr(last_chunk, "usage_metadata", None):
                actual_tokens = last_chunk.usage_metadata.candidates_token_count or 0
        except Exception as exc:
            log.warning(f"[TOKEN_ERR ] run={run_id} job={job_id} gemini token count unavailable: {exc!r}")
            actual_tokens = 0
        duration_ms = int((time.perf_counter() - t0) * 1000)
        log.info(f"[LLM_END   ] run={run_id} job={job_id} provider=gemini model={model} duration_ms={duration_ms} actual_tokens={actual_tokens}")
        return actual_tokens
    except Exception as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        log.error(f"[LLM_ERROR ] run={run_id} job={job_id} provider=gemini model={model} duration_ms={duration_ms} error={exc!r}")
        raise
```

### 2E. `packages/providers/ollama_provider.py`

Ollama's final chunk has `done: True` and `eval_count`. Read inline.

```python
async def stream(self, model, prompt, max_tokens, run_id, job_id, on_token) -> int:
    import ollama
    t0 = time.perf_counter()
    log.info(f"[LLM_START ] run={run_id} job={job_id} provider=ollama model={model} prompt_chars={len(prompt)}")
    try:
        client = ollama.AsyncClient(host=self._base_url)
        actual_tokens = 0
        async for chunk in await client.generate(model=model, prompt=prompt, stream=True):
            if chunk.get("response"):
                await on_token(chunk["response"])
            # Token count extraction — silenced on failure
            try:
                if chunk.get("done"):
                    actual_tokens = chunk.get("eval_count", 0) or 0
            except Exception as exc:
                log.warning(f"[TOKEN_ERR ] run={run_id} job={job_id} ollama token count unavailable: {exc!r}")
        duration_ms = int((time.perf_counter() - t0) * 1000)
        log.info(f"[LLM_END   ] run={run_id} job={job_id} provider=ollama model={model} duration_ms={duration_ms} actual_tokens={actual_tokens}")
        return actual_tokens
    except Exception as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        log.error(f"[LLM_ERROR ] run={run_id} job={job_id} provider=ollama model={model} duration_ms={duration_ms} error={exc!r}")
        raise
```

### 2F. `apps/dispatcher/app/dispatcher.py` — `attempt_stream()` change

```python
# Before (async generator):
async def attempt_stream(provider, model_id):
    full_text = ""
    async for token in provider.stream(model_id, prompt, 4096, run_id_str, job_id_str):
        full_text += token
        await sse_manager.publish(run_id_str, "job_token", {"job_id": job_id_str, "token": token})
    return full_text

# After (callback pattern — returns (full_text, actual_tokens)):
async def attempt_stream(provider, model_id):
    tokens: list[str] = []

    async def on_token(token: str) -> None:
        tokens.append(token)
        await sse_manager.publish(run_id_str, "job_token", {"job_id": job_id_str, "token": token})

    actual_tokens = await provider.stream(model_id, prompt, 4096, run_id_str, job_id_str, on_token)
    return "".join(tokens), actual_tokens
```

All call sites update to: `full_text, actual_tokens = await attempt_stream(primary_provider, primary_model_id)`

---

## Phase 3 — Token Recording (Dispatcher)

### 3A. `_record_token_usage()` in `dispatcher.py`

Called immediately after `full_text, actual_tokens = await attempt_stream(...)`, before JSON parsing. **The entire function is non-raising** — a DB write failure logs and returns silently so job completion is unaffected.

```python
async def _record_token_usage(job: Job, actual_tokens: int, session: AsyncSession) -> None:
    try:
        record = TokenUsage(
            job_id=job.id,
            run_id=job.run_id,
            role=job.role,
            model=job.model,
            complexity=job.complexity,
            estimated_tokens=job.estimated_tokens,
            actual_tokens=actual_tokens,
        )
        session.add(record)
        job.actual_tokens = actual_tokens
        session.add(job)
        # Committed together with job.status = "completed" by the caller
        log.info(
            f"[TOKEN_REC ] run={str(job.run_id)[:8]} job={str(job.id)[:8]} "
            f"role={job.role} model={job.model} complexity={job.complexity} "
            f"estimated={job.estimated_tokens} actual={actual_tokens}"
        )
    except Exception as exc:
        log.warning(
            f"[TOKEN_ERR ] run={str(job.run_id)[:8]} job={str(job.id)[:8]} "
            f"failed to record token usage — skipping: {exc!r}"
        )
        # Never re-raise — job completion must not be blocked by recording failure
```

### 3B. Dispatcher warning guard

Before `attempt_stream()` is called. **The entire guard is non-raising** — a settings read failure logs and skips the check.

```python
try:
    max_key = f"max_tokens_{job.model.replace('/', '_').replace(':', '_')}"
    async with AsyncSessionLocal() as s:
        setting = await s.get(AppSetting, max_key)
    max_val = int(setting.value) if setting else None
    if max_val and job.estimated_tokens and job.estimated_tokens > max_val:
        await sse_manager.publish(run_id_str, "job_token_warning", {
            "job_id": job_id_str,
            "role": job.role,
            "model": job.model,
            "estimated_tokens": job.estimated_tokens,
            "max_tokens": max_val,
        })
        log.warning(
            f"[TOKEN_WARN] run={run_id_str} job={job_id_str} role={job.role} "
            f"estimated={job.estimated_tokens} exceeds configured max={max_val} for {job.model}"
        )
        # Non-blocking — execution continues regardless
except Exception as exc:
    log.warning(
        f"[TOKEN_ERR ] run={run_id_str} job={job_id_str} "
        f"warning guard failed — skipping check: {exc!r}"
    )
    # Never re-raise — job must start even if the check fails
```

---

## Phase 4 — Token Inspector Agent

### 4A. Frontmatter

```yaml
---
role: token_inspector
description: Auto-injected after the planner; analyses historical token usage per role/model/complexity, revises the planner's estimates using real data or a static baseline, and flags jobs that exceed per-model limits.
model: gemini/gemini-2.0-flash
temperature: 0.1
max_tokens: 2048
tools: []
output_schema: token_budget_report
---
```

**Why Flash:** This is arithmetic + table lookup — no strategic reasoning required. Flash is fast and cheap, critical since this runs on every plan in every routing mode.

### 4B. Static baseline table (embedded in agent prompt)

Built-in reference using the `output_limit` values already in each `ModelInfo` as the ceiling. Rule: use baseline when `data_points < 5` for a `(role, model, complexity)` combination; mark as `"source": "baseline"`.

| Role | Model | C1 | C2 | C3 | C4 | C5 |
|---|---|---|---|---|---|---|
| planner | openai/gpt-4o | 500 | 900 | 1500 | 2500 | 4000 |
| solution_designer | openai/gpt-4o | 700 | 1200 | 2200 | 3200 | 4000 |
| database_architect | gemini/gemini-2.5-pro | 800 | 1500 | 2800 | 4500 | 7000 |
| backend_developer | gemini/gemini-2.5-pro | 1000 | 2500 | 4500 | 6500 | 8000 |
| frontend_developer | gemini/gemini-2.5-pro | 900 | 2000 | 3800 | 6000 | 8000 |
| unit_tester | gemini/gemini-2.0-flash | 600 | 1200 | 2200 | 3500 | 5000 |
| integration_tester | gemini/gemini-2.5-pro | 800 | 1800 | 3500 | 5500 | 8000 |
| reviewer_backend | openai/gpt-4o | 600 | 1200 | 2000 | 3000 | 4000 |
| reviewer_frontend | openai/gpt-4o | 500 | 1000 | 1800 | 2800 | 4000 |
| debugger | gemini/gemini-2.5-pro | 500 | 1200 | 2500 | 4000 | 6000 |
| devops | openai/gpt-4o-mini | 600 | 1200 | 2000 | 3000 | 4000 |
| documentation_writer | openai/gpt-4o-mini | 800 | 1800 | 3000 | 4000 | 4000 |
| context_summarizer | gemini/gemini-2.0-flash | 300 | 500 | 800 | 1200 | 2000 |

### 4C. Input context injected by dispatcher

```json
{
  "subtask_list": { "...planner output..." },
  "historical_averages": {
    "backend_developer::gemini/gemini-2.5-pro::3": { "avg": 4120, "count": 8 },
    "solution_designer::openai/gpt-4o::2": { "avg": 1820, "count": 3 }
  },
  "model_limits": {
    "openai/gpt-4o": 4096,
    "gemini/gemini-2.5-pro": 8192
  }
}
```

The dispatcher pre-aggregates `historical_averages` via GROUP BY on `token_usage` before creating the inspector job. The agent receives clean data — no DB access. `model_limits` merges `AppSetting` overrides (priority) with `ModelInfo.output_limit` defaults.

### 4D. Output schema

```json
{
  "type": "token_budget_report",
  "total_estimated_tokens": 28400,
  "confidence": "high | medium | low",
  "per_job": [
    {
      "index": 0,
      "role": "solution_designer",
      "model": "openai/gpt-4o",
      "complexity": 3,
      "planner_estimate": 3000,
      "inspector_estimate": 2200,
      "source": "historical | baseline",
      "data_points": 12,
      "exceeds_limit": false,
      "limit": 4096
    }
  ],
  "warnings": [
    {
      "index": 2,
      "role": "backend_developer",
      "issue": "inspector_estimate (8100) exceeds model max (8192). Close to ceiling — consider complexity reduction or context_summarizer."
    }
  ]
}
```

Confidence: `high` = all jobs ≥ 5 data points; `medium` = some baseline values used; `low` = no historical data at all.

### 4E. Pipeline position

**Auto-route mode** — token inspector runs before `awaiting_approval`:

```
planner (index 0) completes
  ↓ dispatcher sees routing_mode=auto_route
  ↓ _inject_token_inspector() called (wrapped in try/except)
  ↓ creates token_inspector job (index=1, depends_on=[0], status=ready)
  ↓ does NOT set awaiting_approval yet
token_inspector (index 1) completes (or fails)
  ↓ dispatcher detects role=token_inspector in execute_job completion handler
  ↓ sets run.status = "awaiting_approval"
  ↓ emits planner_review SSE — includes token_budget_report if job succeeded,
    omits it silently if job failed (pipeline continues regardless)
[user sees plan review — with or without budget report]
  ↓ user approves → subtasks spawn at index 2+
```

**Manual mode** — token inspector runs parallel, advisory only:

```
planner (index 0) completes
  ↓ dispatcher spawns all subtasks immediately (as today)
  ↓ _inject_token_inspector() also called (wrapped in try/except)
  ↓ token_inspector inserted (index=N+1, depends_on=[0], status=ready)
token_inspector runs in parallel with solution_designer
  ↓ completes → job_completed SSE event (advisory job card in frontend)
  ↓ does NOT block any other job
```

### 4F. `_inject_token_inspector()` — fully non-raising

**The entire function is wrapped in `try/except`.** If it fails for any reason, the pipeline continues without the inspector — the planner's estimates are used as-is.

```python
async def _inject_token_inspector(
    planner_output: dict,
    run: Run,
    planner_index: int,
    next_index: int,
    session: AsyncSession,
    run_id_str: str,
) -> None:
    try:
        subtasks = planner_output.get("subtasks", [])
        historical = await _query_token_averages(session, subtasks)
        model_limits = await _query_model_limits(session)

        inspector_job = Job(
            run_id=run.id,
            index=next_index,
            role="token_inspector",
            model="gemini/gemini-2.0-flash",
            description="Analyse token budget for the planned DAG.",
            depends_on=[planner_index],
            status="ready",
            input_context={
                "subtask_list": planner_output,
                "historical_averages": historical,
                "model_limits": model_limits,
            },
        )
        session.add(inspector_job)
        log.info(
            f"[TOKEN_INJ ] run={run_id_str} token_inspector injected at "
            f"index={next_index} depends_on=[{planner_index}]"
        )
    except Exception as exc:
        log.warning(
            f"[TOKEN_ERR ] run={run_id_str} failed to inject token_inspector "
            f"— pipeline continues without it: {exc!r}"
        )
        # Never re-raise

async def _query_token_averages(session: AsyncSession, subtasks: list) -> dict:
    try:
        # GROUP BY (role, model, complexity) on token_usage table
        # Returns dict keyed "role::model::complexity" → {"avg": float, "count": int}
        ...
        return averages
    except Exception as exc:
        log.warning(f"[TOKEN_ERR ] failed to query token averages — using baseline only: {exc!r}")
        return {}  # inspector falls back to static baseline entirely

async def _query_model_limits(session: AsyncSession) -> dict:
    try:
        # Load AppSetting rows with key prefix "max_tokens_"
        # Merge with ModelInfo.output_limit defaults from provider registry
        ...
        return limits
    except Exception as exc:
        log.warning(f"[TOKEN_ERR ] failed to query model limits — no limits enforced: {exc!r}")
        return {}  # inspector treats all jobs as within limit
```

---

## Phase 5 — Backend API Routes

New file: `apps/dispatcher/app/routes/token_inspector.py`

```
GET  /token-inspector/history
     Query params: role?, model?, limit=100
     Response: { entries: [{ role, model, complexity, avg_actual, avg_estimated, data_points, accuracy_pct }] }
     SQL: SELECT role, model, complexity,
               AVG(actual_tokens), AVG(estimated_tokens), COUNT(*)
          FROM token_usage
          GROUP BY role, model, complexity
          ORDER BY role, model, complexity

GET  /token-inspector/limits
     Response: { limits: [{ model, max_tokens, is_default }] }
     Sources: AppSetting "max_tokens_*" keys merged with ModelInfo.output_limit defaults

POST /token-inspector/limits
     Body: { model: str, max_tokens: int | null }
     Upserts AppSetting key="max_tokens_{model_sanitized}"
     null value = delete override (reverts to output_limit default)
```

Register in `main.py` alongside existing routers.

---

## Phase 6 — Frontend

### 6A. New settings tab — `apps/frontend/src/app/settings/page.tsx`

```ts
{ id: "token-inspector", label: "Token Inspector", available: true },
```

### 6B. `TokenLimits.tsx` — per-model max token configuration

- One row per model from `getProviders()`, using `ModelInfo.output_limit` as the displayed default
- Columns: Provider badge | Model | Default Limit | Custom Limit (editable) | Save
- Empty custom limit = remove override, revert to `output_limit` default
- `GET /token-inspector/limits` on mount, `POST /token-inspector/limits` on save

### 6C. `TokenHistory.tsx` — historical usage table

- Columns: Role | Model | Complexity | Avg Actual | Planner Avg | Data Points | Accuracy %
- Accuracy %: `(1 - |actual - estimated| / actual) * 100`, rounded to 1 decimal
- Confidence badge per row: green (≥ 5 pts) / yellow (2–4) / grey (1)
- Empty state: "No token history yet. Data accumulates as runs complete."
- Grouped by role, columns sortable

### 6D. New types — `src/lib/types.ts`

```ts
export interface TokenLimit {
  model: string;
  max_tokens: number;    // effective limit (custom override or ModelInfo.output_limit default)
  is_default: boolean;   // true = output_limit, false = user override
}

export interface TokenHistoryEntry {
  role: string;
  model: string;
  complexity: number | null;
  avg_actual_tokens: number;
  avg_estimated_tokens: number | null;
  data_points: number;
  accuracy_pct: number | null;
}

// Add to SSEEventType union:
// | "job_token_warning"
```

### 6E. New API functions — `src/lib/api.ts`

```ts
getTokenLimits(): Promise<TokenLimit[]>
saveTokenLimit(model: string, max_tokens: number | null): Promise<void>
getTokenHistory(): Promise<TokenHistoryEntry[]>
```

### 6F. `job_token_warning` SSE handling — `RunView.tsx`

Add `"job_token_warning"` to `handleSSEEvent`. Store warnings by `job_id` in `warningsByJob` state. Pass into `JobCard.tsx` to render a yellow banner:

> ⚠ Estimated {estimated_tokens} tokens exceeds configured max of {max_tokens} for {model}. Job will still run.

---

## Phase 7 — Planner Prompt Update

One sentence added to `packages/agents/planner.md` in the Output Schema section, after the field definitions:

> `complexity` (1–5) and `estimated_tokens` are required on every subtask. The `token_inspector` agent refines these estimates using historical data — your values are the initial input, not the final answer.

---

## Complete File Change List

### New files

| File | Purpose |
|---|---|
| `packages/agents/token-inspector.md` | Token inspector agent prompt |
| `apps/dispatcher/app/routes/token_inspector.py` | History + limits API routes |
| `apps/dispatcher/alembic/versions/005_add_token_usage_table.py` | Creates `token_usage` table + indexes |
| `apps/dispatcher/alembic/versions/006_add_actual_tokens_to_jobs.py` | Adds `actual_tokens` to `jobs` |
| `apps/frontend/src/components/settings/TokenLimits.tsx` | Per-model limit config UI |
| `apps/frontend/src/components/settings/TokenHistory.tsx` | Historical usage table UI |

### Modified files

| File | Change summary |
|---|---|
| `packages/providers/base.py` | `stream()` Protocol: add `on_token` callback param, return `int` |
| `packages/providers/openai_provider.py` | New `stream()` signature; capture `usage.completion_tokens`; token error silenced |
| `packages/providers/anthropic_provider.py` | New `stream()` signature; capture `get_final_usage().output_tokens`; token error silenced |
| `packages/providers/gemini_provider.py` | New `stream()` signature; capture last chunk `candidates_token_count`; token error silenced |
| `packages/providers/ollama_provider.py` | New `stream()` signature; capture `eval_count` from done chunk; token error silenced |
| `apps/dispatcher/app/models.py` | Add `TokenUsage` model; add `actual_tokens` to `Job` |
| `apps/dispatcher/app/dispatcher.py` | `attempt_stream()` callback pattern; `_record_token_usage()`; `_inject_token_inspector()`; `_query_token_averages()`; `_query_model_limits()`; warning guard; `token_inspector` completion handler — all non-raising |
| `apps/dispatcher/app/main.py` | Register `token_inspector` router |
| `apps/frontend/src/app/settings/page.tsx` | Add "Token Inspector" tab |
| `apps/frontend/src/lib/types.ts` | Add `TokenLimit`, `TokenHistoryEntry`, `job_token_warning` SSE type |
| `apps/frontend/src/lib/api.ts` | Add 3 new API functions |
| `apps/frontend/src/components/RunView.tsx` | Handle `job_token_warning` SSE event |
| `packages/agents/planner.md` | Add note that estimates feed `token_inspector` |

---

## Implementation Order

1. **Phase 1** — DB models (`TokenUsage`, `actual_tokens` on `Job`) + migrations 005 + 006
2. **Phase 2** — Provider layer: update all 4 providers + `base.py` + `attempt_stream()` in dispatcher
3. **Phase 3** — `_record_token_usage()` + warning guard in dispatcher (both non-raising)
4. **Phase 4** — `token-inspector.md` agent + `_inject_token_inspector()` + helper queries (all non-raising)
5. **Phase 5** — Backend API routes + register in `main.py`
6. **Phase 6** — Frontend components, types, API functions, SSE handler
7. **Phase 7** — Planner prompt update
