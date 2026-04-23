# AGENTS.md — AI Context for myProjectTeam

Read this before touching any code. It tells you what the system does, how it is structured, every key architectural decision and why it was made, and the gotchas that have already bitten us.

---

## Quick Reference

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, TypeScript, Tailwind CSS, shadcn/ui |
| Backend | FastAPI, Python 3.12, SQLModel, asyncpg |
| Database | PostgreSQL 16, Alembic migrations |
| LLM Providers | Anthropic, OpenAI, Google Gemini, Ollama (local) |
| RAG | ChromaDB + sentence-transformers |

| What | Where |
|---|---|
| FastAPI app entry | `apps/dispatcher/app/main.py` |
| Job executor + LLM routing | `apps/dispatcher/app/dispatcher.py` |
| Scheduler loop | `apps/dispatcher/app/scheduler.py` |
| DB models (Run, Job, SSEEvent, ContextSource, TokenUsage) | `apps/dispatcher/app/models.py` |
| Config / env settings | `apps/dispatcher/app/config.py` |
| API routes | `apps/dispatcher/app/routes/` |
| Agent system prompts | `packages/agents/*.md` |
| Prompt builder | `packages/prompts/prompt_builder.py` |
| Frontend API client | `apps/frontend/src/lib/api.ts` |
| Frontend types | `apps/frontend/src/lib/types.ts` |
| Provider hook | `apps/frontend/src/lib/useProviders.ts` |

---

## Development Workflow

```bash
# Start the full stack
docker compose up -d

# Backend only (hot reload via volume mount)
docker compose up -d dispatcher

# Run database migrations
docker compose exec dispatcher alembic upgrade head
# or via make:
make migrate

# Frontend dev server
cd apps/frontend && npm run dev

# View live logs
docker compose logs -f dispatcher

# Rebuild after Dockerfile changes
docker compose up -d --build dispatcher
```

---

## Behavioral Guidelines

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

### 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them — don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it — don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: every changed line should trace directly to the user's request.

### 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

## Critical Technical Patterns

### LLM model naming — provider determined by string prefix
```
claude-*        → Anthropic SDK
openai/<model>  → OpenAI SDK
gemini/<model>  → Google Generative AI SDK
ollama/<model>  → Ollama SDK (host.docker.internal:11434)
```
`pick_llm_client(model)` in `dispatcher.py` does prefix-based routing. Never use a model string that doesn't match one of these patterns.

### Alembic — always use DATABASE_URL, never alembic.ini
`alembic.ini` has a hardcoded `localhost` URL. `alembic/env.py` overrides it from `DATABASE_URL`. Run migrations via `make migrate` (inside the container). Never edit `alembic.ini`'s `sqlalchemy.url` directly.

### Docker volume mount wipes /app
`./apps/dispatcher:/app:cached` replaces everything under `/app` at container start. Python packages are installed to `/packages` at build time so they survive the overlay. Never install packages to `/app` in the Dockerfile.

### Datetime must be timezone-naive
Postgres `TIMESTAMP WITHOUT TIME ZONE` rejects timezone-aware datetimes from asyncpg. Always use the `_now()` helper in `models.py` — it calls `.replace(tzinfo=None)`. Never pass `datetime.now(timezone.utc)` directly to a model field.

### agents_dir is relative to /app
`settings.agents_dir = "packages/agents"` resolves to `/app/packages/agents` inside the container. Do not change it to an absolute path without updating the Dockerfile volume mount.

### New API keys require a container recreate
`config.py` reads keys at import time. Adding a key to `.env` while the container is running requires `docker compose up -d dispatcher` — a plain restart does not reload it.

### Never use logging.basicConfig or print
All modules import `log` from `app.log_setup`. Using `print` or `logging.basicConfig` anywhere in the dispatcher bypasses the structured log format and the rotating file handler.

---

## What this system does

A user submits a task description via a Next.js UI. The dispatcher creates a **Run**, then a **Planner** AI agent decomposes it into a directed acyclic graph (DAG) of **Jobs** — one per specialised agent role. Jobs are stored in Postgres. A polling scheduler picks up ready jobs (all dependencies completed), calls the appropriate LLM (Anthropic, OpenAI, Google Gemini, or local Ollama), and streams tokens back to the browser via Server-Sent Events (SSE). The user watches agents work in real time.

---

## Monorepo layout

```
apps/dispatcher/
  app/
    config.py           Pydantic-settings; reads .env. Holds anthropic_api_key,
                        gemini_api_key, openai_api_key, ollama_base_url, etc.
    database.py         SQLAlchemy async engine + session factory.
    models.py           SQLModel tables: Run, Job, SSEEvent, ContextSource, TokenUsage.
    log_setup.py        Central logging: stdout + daily rotating file at logs/dispatcher.log.
                        All modules import `log` from here — never use logging.basicConfig.
    main.py             FastAPI app, CORS, HTTP middleware for request/response logging,
                        lifespan (starts scheduler task).
    dispatcher.py       execute_job() — builds prompt, calls LLM, writes output to DB,
                        publishes SSE. Also: _spawn_subtasks, _promote_ready_jobs,
                        _maybe_complete_run, _inject_input_contexts (with auto
                        context_summarizer insertion), _handle_reviewer_completion
                        (revision loop logic).
    scheduler.py        scheduler_loop() — polls DB every 2s, picks up ready jobs,
                        spawns asyncio.Task per job.
    sse.py              In-memory SSE channel manager (SSEManager).
    routes/
      runs.py           POST /runs (creates Run + planner job), GET /runs/{id}
      jobs.py           GET /runs/{id}/jobs
      sse.py            GET /runs/{id}/stream  (EventSource endpoint)
      context.py        POST /context/upload, POST /context/github  (RAG ingestion)
      providers.py      GET /providers  (list all models with output_limit per provider)
      settings.py       GET/PUT /settings  (app-level key-value settings)
      token_inspector.py  GET /token-inspector/history, GET /token-inspector/limits,
                          POST /token-inspector/limits
  alembic/
    env.py              Reads DATABASE_URL env var — overrides alembic.ini's localhost default.
    versions/
      001_initial_schema.py       Creates runs, jobs, sse_events, context_sources tables.
      002_add_routing_fields.py   Adds routing_mode, preferred_provider, agent_models to runs.
      003_add_settings_table.py   Adds app_settings table.
      004_add_revision_count_to_jobs.py  Adds revision_count INTEGER DEFAULT 0 to jobs.
      005_add_token_usage_table.py       Creates token_usage table + two indexes.
      006_add_actual_tokens_to_jobs.py   Adds actual_tokens INTEGER nullable to jobs.
  alembic.ini           sqlalchemy.url = localhost — only used as fallback when DATABASE_URL unset.

apps/frontend/
  src/lib/
    types.ts            Run, Job, CreateRunRequest, SSEEvent TypeScript interfaces.
    api.ts              Thin fetch wrapper: createRun, getRun, getJobs, openSSEStream.
  src/components/
    TaskForm.tsx         Submit form — task description, routing mode, PM model selector,
                         per-agent model table (Manual mode), provider preference (Auto mode).
    JobCard.tsx          Single job status card with role badge and token output.
    SSEStream.tsx        Connects EventSource, dispatches events to parent.
    RunView.tsx          Combines SSEStream + JobCard list for a live run page.
    settings/
      TokenLimits.tsx     Per-model max token configuration. One editable row per model;
                          saves custom overrides to /token-inspector/limits.
      TokenHistory.tsx    Historical token usage table. Columns: Role | Model | Complexity |
                          Avg Actual | Planner Avg | Data Points | Accuracy %. Confidence
                          badge per row.
  src/app/
    page.tsx             Home — TaskForm.
    runs/[id]/page.tsx   Run detail — RunView.
    settings/page.tsx    Settings — tabs: General | Token Inspector.

packages/prompts/
  token_counter.py       Tiktoken-based token counting.
  context_formatter.py   Formats context chunks for injection into prompts.
  prompt_builder.py      build_prompt(agent_md_path, **variables)
                         Loads agent system prompt from .md, strips YAML frontmatter,
                         replaces {{key}} placeholders with provided values.

packages/rag/
  vector_store.py        Wraps ChromaDB. Stores and queries text chunks as embeddings.
  ingest.py              Splits a file into chunks, embeds via sentence-transformers,
                         stores in ChromaDB.
  github_fetcher.py      Clones a GitHub repo to /tmp, lists relevant source files.
  context_builder.py     Given a query, retrieves top-N relevant chunks from ChromaDB.

packages/agents/              Agent system prompts — one .md file per role.
  planner.md               Produces the Job DAG (subtask_list JSON). Enforces an explicit
                           14-role allowlist; includes DAG rules for all new agents.
  solution_designer.md     Architecture decisions before any code.
  backend_developer.md     FastAPI, SQLModel, Python work. Handles revision pass.
  frontend_developer.md    Next.js, React, TypeScript work. Handles revision pass.
  unit-tester.md           Isolated unit tests (mocks only, no DB/network). Fast.
  integration-tester.md    Real Postgres tests, SSE stream validation, scheduler coverage.
  reviewer_backend.md      Backend code + security review (OWASP Top 10).
  reviewer_frontend.md     Frontend review (gpt-4o, upgraded from gpt-4o-mini).
  debugger.md              Fixes failing tests from unit or integration tester.
  devops.md                Risk assessment (early) + Docker/K8s/CI (late). Quantitative thresholds.
  database_architect.md    Schema and index design.
  project_manager.md       High-level brief — feeds into planner (brainstorm mode).
  context-summarizer.md    Auto-injected when deps > 15 KB. Never manually added to DAG.
  token-inspector.md   Auto-injected after the planner. Analyses historical token usage
                       per role/model/complexity, revises estimates using real data or a
                       static baseline, and flags jobs that exceed per-model limits.
                       Never manually added to the DAG.
  documentation-writer.md  Optional final node. README + API ref + deployment guide.
  tester.md.deprecated     Original tester — split into unit-tester + integration-tester.

logs/
  dispatcher.log         Daily rotating log file. Bind-mounted from host at ./logs.
                         Previous day's file is deleted at midnight UTC (backupCount=0).
```

---

## Data model

```
Run (1) ──── (N) Job
 |                |
 └── (N) SSEEvent └── (N) SSEEvent
 |                |
 └── (N) ContextSource └── (N) TokenUsage
```

**Run** — one user request. Fields: `id`, `task_description`, `routing_mode` (manual/auto_route), `pm_model`, `brainstorm_enabled`, `status` (pending → running → completed/failed), `created_at`, `completed_at`.

**Job** — one agent execution within a run. Fields: `id`, `run_id`, `index` (position in DAG), `role` (maps to agent .md filename), `model` (LLM string e.g. `openai/gpt-4o`), `description`, `depends_on` (list of job indexes that must complete first), `status` (pending → ready → running → completed/failed), `input_context` (JSONB — outputs of dependency jobs, keyed `job_{index}`), `output` (JSONB — parsed JSON from LLM response), `complexity` (1–5), `estimated_tokens`, `actual_tokens` (INTEGER nullable — actual output token count from the provider API, written after job completion), `revision_count` (INTEGER, default 0 — guards the reviewer→developer feedback loop; max 1 revision pass per reviewer).

**TokenUsage** — one row written per completed job. Fields: `id`, `job_id` (FK to jobs), `run_id` (FK to runs), `role`, `model`, `complexity` (1–5), `estimated_tokens` (planner's estimate), `actual_tokens` (real count from provider API), `recorded_at`. Indexed on `(run_id)` and `(role, model, complexity)` for the token inspector's GROUP BY queries.

**SSEEvent** — append-only log of streaming events. Types: see SSE event types section below.

**ContextSource** — tracks what has been indexed into ChromaDB for a run (file uploads, GitHub repos).

---

## How a run executes (step by step)

1. `POST /runs` creates a Run row (status=pending) **and immediately creates the first Job**: role=`planner`, model=`pm_model`, status=`ready`.
2. `scheduler_loop()` polls every 2s. It finds the `ready` planner job, flips it to `running`, and spawns an `asyncio.Task`.
3. `dispatcher.py:execute_job()` loads `packages/agents/planner.md`, builds the prompt by injecting `{{task_description}}` and `{{dependencies_output}}`, calls the LLM, streams tokens via SSE.
4. The planner returns a `subtask_list` JSON: array of `{index, role, model, description, depends_on, complexity, estimated_tokens}`.
5. `_spawn_subtasks()` creates one Job row per subtask. Jobs with `depends_on=[]` get status=`ready` immediately; others get `pending`.
5a. (auto_route mode only) `_inject_token_inspector()` is called (wrapped in `try/except`). A `token_inspector` job is inserted at the next index with `depends_on=[planner_index]`, status=`ready`. The run is NOT set to `awaiting_approval` yet — the token inspector runs first. If `_inject_token_inspector()` fails for any reason, the pipeline continues without it.
6. `_inject_input_contexts()` fills `input_context` for newly-ready jobs. If the serialised payload exceeds `CONTEXT_SUMMARIZER_THRESHOLD_KB` (15 KB by default), a `context_summarizer` job is auto-inserted: it receives the raw payload, and the downstream job's `depends_on` is rewired to `[summarizer_index]` until the summarizer completes.
7. `_promote_ready_jobs()` scans all pending jobs and promotes any whose dependencies are all completed.
8. `scheduler_loop()` picks up ready subtask jobs, runs them in parallel (up to `max_concurrent_jobs`).
9. Each job calls its LLM, streams tokens, writes `output` to DB, marks `completed`.
10. For `reviewer_backend` and `reviewer_frontend` jobs: if `output.verdict == "request_changes"` and `job.revision_count < 1`, `_handle_reviewer_completion()` spawns a revision developer job (pre-built `input_context` with original code + reviewer findings, `revision_count=1`) and a second-pass reviewer job. The second reviewer's verdict is final.
11. (auto_route mode) When the `token_inspector` job completes (or fails), the dispatcher sets `run.status = "awaiting_approval"` and emits a `planner_review` SSE event. If the token inspector succeeded, the event includes the `token_budget_report`; if it failed, the raw planner output is used and no budget report is included. The pipeline does not block on the inspector's verdict.
12. Steps 6–11 repeat after every job completion until all jobs are done.
13. `_maybe_complete_run()` marks the Run `completed` or `failed` once all non-planner jobs have a terminal status.
14. The browser receives every token via `GET /runs/{id}/stream` (SSE).

---

## Model providers and naming convention

Four providers are supported. The model string prefix determines which provider is called:

| Prefix | Provider | Example |
|---|---|---|
| `claude-*` | Anthropic (`anthropic` SDK) | `claude-haiku-4-5`, `claude-sonnet-4-6` |
| `openai/*` | OpenAI (`openai` SDK) | `openai/gpt-4o`, `openai/gpt-4o-mini` |
| `gemini/*` | Google Gemini (`google-generativeai`) | `gemini/gemini-2.5-pro`, `gemini/gemini-2.0-flash` |
| `ollama/*` | Local Ollama (`ollama` SDK) | `ollama/qwen2.5:14b`, `ollama/llama3.1:8b` |

`pick_llm_client(model)` in `dispatcher.py` routes to the correct `_call_*` function. All four call functions share identical structure: log start → stream tokens → publish to SSE → log end.

**Default role-to-provider assignment** (set in each agent's .md frontmatter `model:` field):

| Role group | Model | Rationale |
|---|---|---|
| planner, solution_designer, reviewer_backend, reviewer_frontend, devops, project_manager | `openai/gpt-4o` | Strategic reasoning, planning, code review |
| backend_developer, frontend_developer, database_architect, debugger, integration_tester | `gemini/gemini-2.5-pro` | Precise code generation and complex test setup |
| unit_tester, context_summarizer | `gemini/gemini-2.0-flash` | Formulaic/fast tasks — cheaper model sufficient |
| documentation_writer | `openai/gpt-4o-mini` | Writing task, not deep reasoning |

---

## Agent prompt structure

Every agent `.md` file has two parts:

1. **YAML frontmatter** (stripped by `prompt_builder.py`): `role`, `description`, `model`, `temperature`, `max_tokens`, `output_schema`
2. **Prompt body**: the system prompt text, ending with these two sections that are filled at runtime:

```markdown
## Your Task
{{task_description}}

## Context from Dependencies
{{dependencies_output}}
```

`build_prompt(path, task_description=..., dependencies_output=...)` does a simple `{{key}}` → value substitution. `dependencies_output` is the JSON-serialised `input_context` of the job (outputs from all dependency jobs, keyed `job_0`, `job_1`, etc.).

---

## Logging

All modules import `log` from `app.log_setup` — never use `logging.basicConfig` or `print`. The logger writes to both stdout and `logs/dispatcher.log`.

Log format: `YYYY-MM-DD HH:MM:SS  [TAG      ] message`

| Tag | When it fires |
|---|---|
| `[STARTUP]` / `[SHUTDOWN]` | App lifespan |
| `[API_REQ]` / `[API_RESP]` | Every HTTP request (skips `/health` and SSE stream endpoints) |
| `[LLM_START]` / `[LLM_END]` / `[LLM_ERROR]` | Every LLM call with provider, model, char counts, duration |
| `[JOB_START]` / `[JOB_END]` / `[JOB_ERROR]` | Job lifecycle |
| `[SCHEDULER]` | Batch dispatch events and job promotions |
| `[PLANNER   ]` | Subtask job creation after planner completes |
| `[REVIEW    ]` | auto_route: run paused awaiting user approval of DAG |
| `[BRAINSTORM]` | Brainstorm mode: PM brief produced, planner spawned |
| `[ROUTING   ]` | Model re-resolved at job start (assigned vs. resolved differ) |
| `[FALLBACK  ]` | Primary provider failed; trying fallback provider |
| `[SUMMARIZER]` | Auto-inserted context_summarizer job for an oversized payload |
| `[REVISION  ]` | Reviewer returned request_changes; revision dev + reviewer spawned |
| `[TOKEN_REC ]` | `INFO`: Successful token usage record written to DB after job completion |
| `[TOKEN_WARN]` | `WARNING`: Job estimated tokens exceeds configured per-model max (non-blocking) |
| `[TOKEN_INJ ]` | `INFO`: token_inspector job successfully injected into the DAG |
| `[TOKEN_ERR ]` | `WARNING`: Any token inspector operation failed and was skipped; pipeline continues |
| `[RUN_END   ]` | Run terminal status |

---

## SSE event types

| Type | Payload | When |
|---|---|---|
| `job_started` | `{job_id, role, model}` | Job execution begins |
| `job_token` | `{job_id, token}` | One per streamed LLM token |
| `job_completed` | `{job_id}` | Job finished successfully |
| `job_failed` | `{job_id, error}` | Job failed |
| `run_completed` | `{}` | All jobs done |
| `run_failed` | `{error}` | Run terminal failure |
| `human_input_required` | `{question, options, context_summary}` | PM agent paused for user input |
| `ping` | `{}` | Keepalive every 15s |
| `job_token_warning` | `{job_id, role, model, estimated_tokens, max_tokens}` | Estimated tokens exceeds configured per-model max; job still runs |

---

## Key architectural decisions

### Why Postgres for jobs (not Redis/in-memory)?
Jobs and runs are the system's source of truth. Postgres gives us durability, `SELECT FOR UPDATE SKIP LOCKED` for safe concurrent scheduler polling, and easy inspection via psql. An in-memory queue would lose state on restart.

### Why polling scheduler (not event-driven)?
Simpler to reason about. The scheduler loop queries `WHERE status='ready' FOR UPDATE SKIP LOCKED` every 2 seconds. This is safe under concurrency, easy to test, and trivial to debug.

### Why SSE (not WebSocket)?
Server-sent events are unidirectional (server → browser), which is all we need for token streaming. SSE works over plain HTTP/1.1, requires no handshake upgrade, and is natively supported by browser `EventSource`.

### Why four separate `_call_*` functions (not a unified client)?
Each provider has a different SDK and streaming API shape. Keeping them separate avoids a leaky abstraction layer and makes each one easy to modify independently. All four are wired through `pick_llm_client()` which does prefix-based dispatch.

### Why OpenAI for planning roles and Gemini for coding roles?
Empirical: OpenAI GPT-4o performs better at strategic decomposition, architectural reasoning, and code review. Gemini 2.5 Pro performs better at precise code generation. Using each where it excels reduces cost without sacrificing quality.

### Why ChromaDB (not Postgres pgvector)?
ChromaDB runs in-process with no extra service. For per-run context at current scale, it is the right tradeoff. If scale grows, pgvector would be a natural migration.

### Why are packages/rag and packages/prompts separate from apps/dispatcher?
They are reusable Python packages with their own `pyproject.toml` and test suites. A future CLI tool or second service could import them without depending on FastAPI or the DB.

### Why does the Dockerfile install packages to /packages not /app?
The docker-compose dev volume `./apps/dispatcher:/app:cached` replaces the entire `/app` directory at runtime for hot-reload. Installing to `/packages` keeps them outside the mount point so they survive the volume overlay.

### Why does alembic/env.py override sqlalchemy.url from DATABASE_URL?
`alembic.ini` has a hardcoded `localhost` URL for running migrations on the host during development. Inside Docker, `DATABASE_URL` points to the `postgres` container hostname. `env.py` reads the env var and overrides the ini value so migrations work in both environments.

### Why does POST /runs create the planner job immediately?
Originally the scheduler created the planner job, which caused a race where a new run sat in `pending` for up to 2s before anything happened. Creating it in the POST handler makes the job visible in the `GET /runs/{id}/jobs` response immediately and lets the scheduler pick it up on the very next tick.

### Why is the token inspector non-blocking by design?
Every token inspector operation (recording, injection, querying, warning) is wrapped in `try/except`. On any error it logs at WARNING or ERROR level and continues. The feature is advisory — it must never prevent a job from starting, a job from completing, or a run from finishing. This was a deliberate design constraint: the token cost of instrumentation is zero if it fails.

---

## Config (`apps/dispatcher/app/config.py`)

All settings read from environment / `.env` file via `pydantic-settings`:

| Setting | Default | Notes |
|---|---|---|
| `database_url` | `...@localhost:5432/...` | Overridden by `DATABASE_URL` env var |
| `anthropic_api_key` | `""` | Required for `claude-*` models |
| `gemini_api_key` | `""` | Required for `gemini/*` models |
| `openai_api_key` | `""` | Required for `openai/*` models |
| `ollama_base_url` | `http://localhost:11434` | Inside Docker: `http://host.docker.internal:11434` |
| `chroma_persist_dir` | `/data/chroma` | Docker volume path |
| `agents_dir` | `packages/agents` | Relative to dispatcher working dir `/app` → resolves to `/app/packages/agents` |
| `scheduler_interval_seconds` | `2.0` | Polling frequency |
| `max_concurrent_jobs` | `5` | Max parallel LLM calls |
| `context_summarizer_threshold_kb` | `15` | Auto-insert context_summarizer when deps payload exceeds this size |

---

## Known gotchas

1. **alembic.ini has `localhost`** — always run migrations via `make migrate` (inside the container) or set `DATABASE_URL` before running alembic directly. The `env.py` override handles this automatically.

2. **Volume mount wipes /app** — `./apps/dispatcher:/app:cached` replaces everything under `/app` at container start. Never install Python packages there at build time; use `/packages` (the Dockerfile does this).

3. **agents_dir is relative** — `settings.agents_dir = "packages/agents"` resolves relative to the process working directory, which is `/app` inside the container. This gives `/app/packages/agents`. The path `../../packages/agents` would resolve to `/packages/agents` (which doesn't exist). Don't change this to an absolute path unless you also update the Dockerfile volume mount.

4. **CORS is hardcoded to localhost:3000** — if you run the frontend on a different port, update `allow_origins` in `main.py`.

5. **Ollama runs on the host, not in Docker** — `OLLAMA_BASE_URL` is set to `http://host.docker.internal:11434` in docker-compose.yml. The `ollama` service definition in docker-compose.yml exists but is not used; Ollama should be running natively on the host.

6. **sentence-transformers downloads a model on first use** — first ingest call takes 1–2 minutes while the embedding model downloads. Subsequent calls are fast.

7. **Job output parsing** — `dispatcher.py` extracts JSON from the LLM response by finding the first `{` and last `}`. If the model outputs free text with no JSON, `output` will be `{"type": "raw", "content": "..."}`. Agent prompts must specify JSON output schemas and the `{{task_description}}` / `{{dependencies_output}}` placeholders — without them the agent never receives its task.

8. **Datetime must be timezone-naive** — the Postgres `TIMESTAMP WITHOUT TIME ZONE` columns don't accept timezone-aware datetimes from asyncpg. The `_now()` helper in `models.py` calls `.replace(tzinfo=None)` to strip the UTC timezone before storing.

9. **New providers need API keys at container start** — `config.py` reads keys at import time via pydantic-settings. If you add `GEMINI_API_KEY` or `OPENAI_API_KEY` to `.env` after the container is running, you must recreate the container (`docker compose up -d dispatcher`) to pick them up — a restart alone is not sufficient.

10. **agentModels UI selections are not yet wired to the backend** — `TaskForm.tsx` has per-agent model dropdowns in Manual mode, but `agentModels` is not currently included in the `createRun()` API call. The planner always assigns models from its own prompt logic. This will be fixed in the next sprint — see `ROUTING_PLAN.md`.

11. **token_inspector runs before awaiting_approval in auto_route mode** — the run does not pause for user approval until the token inspector job completes. If the inspector job fails (LLM error or injection failure), the `planner_review` SSE event is still emitted but without the `token_budget_report` field. The frontend must handle both cases.

12. **AppSetting key format for model limits** — `max_tokens_{model_sanitized}` where `model_sanitized` replaces `/` and `:` with `_`. For example, `openai/gpt-4o` → `max_tokens_openai_gpt-4o`. This is the key used by both the backend route and the dispatcher warning guard.

---

## Planned next work

- **`security_auditor` agent (v2)**: standalone SAST + OWASP agent, runs after `reviewer_backend`. Will absorb the security alert analysis currently done in devops early mode.
- **`performance_engineer` agent (v2)**: runs after reviewers on hot-path changes (LLM call routes, SSE streaming, scheduler loop, DB-heavy endpoints). Will own server-side operation risk and transaction weight analysis from devops early mode.
- **Rate limiting**: cap LLM call routes (endpoints that trigger LLM calls) — flagged by devops early mode but not yet implemented.
- **Alembic**: `make migrate` target already works. Next schema changes should use autogenerate (`alembic revision --autogenerate -m "description"`).
