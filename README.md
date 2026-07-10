# myProjectTeam

An AI agent orchestration system. You describe a task, the system decomposes it into a DAG of specialised AI agents (solution designer → backend developer → tester → reviewer, etc.), runs them with dependency ordering, and streams results back to the browser in real time.

---

## How it works in one sentence

`POST /runs` with a task description → a Planner agent produces a DAG of jobs → the dispatcher executes jobs in dependency order → tokens stream to the browser via SSE.

---

## Monorepo structure

```
myProjectTeam/
├── apps/
│   ├── dispatcher/          FastAPI backend — API, scheduler, LLM calls, logging
│   └── frontend/            Next.js 14 — UI, SSE streaming, run visualisation
├── packages/
│   ├── agents/              Agent system prompts as Markdown files (.md) — 15 roles
│   ├── prompts/             Token counter, context formatter, prompt builder
│   └── rag/                 ChromaDB vector store + GitHub/file ingestion
├── logs/                    Dispatcher logs (mounted into container)
│   └── planner-logs/        Per-run planner output: raw LLM text + parsed JSON
├── docker-compose.yml       Postgres + Dispatcher (containers)
├── ROUTING_PLAN.md          Planned next work: smart routing + manual wiring
├── Makefile                 Common commands
└── .env.example             All required env vars
```

---

## Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) running
- [Node.js 20+](https://nodejs.org/) and [pnpm](https://pnpm.io/)
- At least one LLM API key — Anthropic, Gemini, OpenAI, DeepSeek, or Ollama Cloud (or run Ollama locally for free)

---

## Local setup

### 1. Environment

```bash
cp .env.example .env
```

Open `.env` and fill in the API keys for the providers you want to use:

```env
ANTHROPIC_API_KEY=sk-ant-...   # for claude-* models
GEMINI_API_KEY=AIza...          # for gemini/* models
OPENAI_API_KEY=sk-...           # for openai/* models
DEEPSEEK_API_KEY=sk-...         # for deepseek/* models
OLLAMA_CLOUD_API_KEY=...        # for ollama-cloud/* models
```

All are optional — only the providers you configure will be available. The system defaults to OpenAI for planning agents and Gemini for coding agents. API keys can also be set after startup via **Settings → Provider API Keys** in the UI.

### 2. Start Postgres

```bash
docker compose up -d postgres
```

### 3. Run migrations

```bash
make migrate
# or: docker compose exec dispatcher alembic upgrade head
```

### 4. Start the dispatcher (Docker)

```bash
docker compose up -d --build dispatcher
```

Check it is healthy:

```bash
curl http://localhost:8000/health
# → {"status":"ok"}
```

### 5. Start the frontend (host)

```bash
cd apps/frontend
pnpm install
NEXT_PUBLIC_API_URL=http://localhost:8000 pnpm dev
```

Open [http://localhost:3000](http://localhost:3000).

---

## Make targets

| Command | What it does |
|---|---|
| `make up` | Start all services via Docker Compose |
| `make down` | Stop all services |
| `make logs` | Tail all container logs |
| `make migrate` | Run Alembic migrations inside the dispatcher container |
| `make test-dispatcher` | Run dispatcher test suite |
| `make test-rag` | Run rag package test suite |
| `make test-prompts` | Run prompts package test suite |

---

## API overview

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `GET` | `/runs` | List all runs (reverse-chronological, used by sidebar) |
| `POST` | `/runs` | Create a new run |
| `GET` | `/runs/{id}` | Get run status |
| `DELETE` | `/runs/{id}` | Delete a run and all its jobs/events |
| `POST` | `/runs/{id}/checkpoint/{job_index}/approve` | Resume a paused run without re-running the job |
| `POST` | `/runs/{id}/checkpoint/{job_index}/retry` | Supersede the paused job and re-run it (body: `{ model?: string }`) |
| `POST` | `/runs/{id}/checkpoint/{job_index}/abort` | Abort the run |
| `GET` | `/runs/{id}/jobs` | List jobs for a run |
| `POST` | `/runs/{id}/jobs/{job_index}/stop` | Stop a running job or intercept a pending/ready one. Body: `{ model?: string }` |
| `GET` | `/runs/{id}/stream` | SSE stream for live tokens |
| `POST` | `/context/upload` | Upload a file for RAG indexing |
| `POST` | `/context/github` | Clone and index a GitHub repo |
| `GET` | `/token-inspector/history` | Historical token usage grouped by role/model/complexity (avg actual, avg estimated, accuracy %) |
| `GET` | `/token-inspector/limits` | Per-model max token limits (custom AppSetting overrides) |
| `POST` | `/token-inspector/limits` | Set or clear a custom max token limit for a model |
| `GET` | `/unknown-models` | Aggregated stats for model strings not matching any known provider/model |

### Create a run — example

```bash
curl -X POST http://localhost:8000/runs \
  -H "Content-Type: application/json" \
  -d '{
    "task_description": "Add a rate-limiting middleware to the FastAPI dispatcher",
    "routing_mode": "auto_route",
    "pm_model": "openai/gpt-4o-mini",
    "brainstorm_enabled": false,
    "client_id": "my-app"
  }'
```

The optional `client_id` field identifies the calling client (e.g. `"vscode-plugin"`, `"studio"`). If omitted it defaults to `"unknown"`. When a model string in `agent_models` doesn't match any known provider model, the request is still accepted but the model + client pair is recorded in **Settings → Unknown Models**.

`routing_mode`:
- `manual` — user selects a model per agent in the frontend before submitting; the planner uses those selections
- `auto_route` — after the planner completes, the `token_inspector` agent runs automatically to analyse token budgets using historical data. Once it finishes, the browser shows a **Review & Approve** panel listing each planned agent with its suggested model, complexity, and inspector token estimate. The user can change model selections before confirming. Execution only starts after the user approves. If `TOKENINSPECTOR_URL` is configured and cross-project historical data exists, the Review panel also shows a **Routing Suggestions** section with model switch recommendations and estimated cost savings.

---

## Supported model providers

| Prefix | Provider | Example models |
|---|---|---|
| `claude-*` | Anthropic | `claude-haiku-4-5`, `claude-sonnet-4-6` |
| `openai/*` | OpenAI | `openai/gpt-4o`, `openai/gpt-4o-mini` |
| `gemini/*` | Google Gemini | `gemini/gemini-2.5-pro`, `gemini/gemini-2.0-flash` |
| `ollama/*` | Local Ollama | `ollama/qwen2.5:14b`, `ollama/llama3.1:8b` |
| `deepseek/*` | DeepSeek API | `deepseek/deepseek-v4-pro`, `deepseek/deepseek-v4-flash`, `deepseek/deepseek-reasoner` |
| `ollama-cloud/*` | Ollama Cloud | `ollama-cloud/kimi-k2-thinking`, `ollama-cloud/qwen3-coder`, `ollama-cloud/mistral-large-3` |

DeepSeek and Ollama Cloud both use the OpenAI-compatible API — no extra SDK dependencies.

Default assignment by role:
- **Planning/analysis roles** (planner, solution_designer, reviewers, devops): `openai/gpt-4o`
- **Coding roles** (backend_developer, frontend_developer, database_architect, debugger): `gemini/gemini-2.5-pro`
- **Tester**: `gemini/gemini-2.0-flash`

When DeepSeek is selected as the preferred provider in Auto-Route mode, planning roles automatically use `deepseek/deepseek-reasoner` and coding roles use `deepseek/deepseek-v4-flash`. When Ollama Cloud is selected, coding roles use `ollama-cloud/qwen3-coder` and review roles use `ollama-cloud/mistral-large-3`.

---

## Key env vars

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://...@localhost:5432/orchestrator` | Inside Docker use `@postgres:5432` |
| `ANTHROPIC_API_KEY` | _(empty)_ | Required for `claude-*` models |
| `GEMINI_API_KEY` | _(empty)_ | Required for `gemini/*` models |
| `OPENAI_API_KEY` | _(empty)_ | Required for `openai/*` models |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | For local Ollama; inside Docker use `http://host.docker.internal:11434` |
| `DEEPSEEK_API_KEY` | _(empty)_ | Required for `deepseek/*` models |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | Override for self-hosted DeepSeek-compatible APIs |
| `OLLAMA_CLOUD_API_KEY` | _(empty)_ | Required for `ollama-cloud/*` models |
| `OLLAMA_CLOUD_BASE_URL` | `https://ollama.com/v1` | Override for custom Ollama Cloud endpoints |
| `CHROMA_PERSIST_DIR` | `/data/chroma` | Docker volume path; for host dev use `./data/chroma` |
| `TOKENINSPECTOR_URL` | _(empty)_ | Optional. When set (e.g. `http://host.docker.internal:8100`), the dispatcher pushes token events to Token Inspector after each job and fetches cross-project routing suggestions for the PlannerReview panel. |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Set at frontend build/dev time |
| `CONTEXT_SUMMARIZER_THRESHOLD_KB` | `15` | Auto-insert context_summarizer when dependency payload exceeds this size |
| `MAX_JOB_DURATION_SECONDS` | `1800` | Hard-stop watchdog per job (30-minute safety net). Raises `job_timeout` checkpoint. |
| `JOB_TIMEOUT_WARNING_SECONDS` | `300` | Global fallback for per-role timeout warning threshold. Override per role via AppSetting `timeout_warning_seconds_<role>`. |

---

## Agent roles

| Role | Default model | Responsibility |
|---|---|---|
| `planner` | `openai/gpt-4o` | Decomposes task into the DAG — first job in every run |
| `project_manager` | `openai/gpt-4o-mini` | High-level brief via multi-turn Q&A (brainstorm mode) |
| `solution_designer` | `openai/gpt-4o` | Architecture and API contracts — always runs first in the DAG |
| `database_architect` | `gemini/gemini-2.5-pro` | Schema, indexes, migrations |
| `backend_developer` | `gemini/gemini-2.5-pro` | FastAPI routes, services, Python packages; handles revision pass |
| `frontend_developer` | `gemini/gemini-2.5-pro` | Next.js components and pages; handles revision pass |
| `unit_tester` | `gemini/gemini-2.0-flash` | Isolated unit tests with mocks — no DB, no network (runs parallel to integration_tester) |
| `integration_tester` | `gemini/gemini-2.5-pro` | API route tests, real Postgres, SSE stream validation (runs parallel to unit_tester) |
| `reviewer_backend` | `openai/gpt-4o` | Code and security review (OWASP Top 10). Triggers revision pass if changes requested. |
| `reviewer_frontend` | `openai/gpt-4o` | Frontend code review — accessibility, React best practices. Triggers revision pass if changes requested. |
| `debugger` | `gemini/gemini-2.5-pro` | Fix failing tests from unit or integration tester |
| `devops` | `openai/gpt-4o-mini` | Risk assessment (early) + Docker Compose, K8s manifests, CI/CD (late) |
| `context_summarizer` | `gemini/gemini-2.0-flash` | Auto-injected by dispatcher when dependency payload > 15 KB. Never added manually. |
| `token_inspector` | `gemini/gemini-2.0-flash` | Auto-injected after planner. Analyses token budgets for the planned DAG against historical averages and model limits. |
| `documentation_writer` | `openai/gpt-4o-mini` | Optional final node — README, API reference, deployment guide |

Agent prompts live in `packages/agents/<role>.md`. Each prompt ends with `{{task_description}}` and `{{dependencies_output}}` placeholders that the dispatcher fills in at execution time.

---

## Logs

The dispatcher writes structured logs to both stdout and `logs/dispatcher.log` (daily rotation, previous day deleted at midnight UTC). The `logs/` directory is bind-mounted from the host so logs persist across container restarts.

For every planner job, the raw LLM response and the parsed output are also written to `logs/planner-logs/<run_id>.json`. Check this file first when debugging planner issues — a `"parsed": {"type": "raw", ...}` entry means JSON extraction failed (likely output truncation).

Log event tags:

| Tag | Meaning |
|---|---|
| `[STARTUP]` / `[SHUTDOWN]` | Container lifecycle |
| `[API_REQ]` / `[API_RESP]` | Every HTTP request with body preview, status, and duration |
| `[LLM_START]` / `[LLM_END]` | LLM call with provider, model, prompt size, response size, duration |
| `[LLM_ERROR]` | LLM failure with error details |
| `[JOB_START]` / `[JOB_END]` / `[JOB_ERROR]` | Job lifecycle |
| `[SCHEDULER]` | Jobs promoted to ready or dispatched |
| `[PLANNER]` | Subtask DAG creation events |
| `[PARSE_ERR]` | JSON extraction failed on LLM output — possible truncation |
| `[PLAN_LOG]` | Planner output written to `logs/planner-logs/<run_id>.json` |
| `[REVIEW]` | Planner review SSE sent; run waiting for user approval |
| `[FALLBACK]` | Primary provider failed; trying next provider in fallback chain |
| `[REVISION]` | Reviewer requested changes; revision dev + second reviewer spawned |
| `[TOKEN_REC]` | Actual token usage recorded for a job |
| `[TOKEN_WARN]` | Estimated tokens exceed configured model limit |
| `[SUMMARIZER]` | Context summarizer auto-injected between jobs |
| `[CHECKPOINT]` | Run paused at a checkpoint, or checkpoint resolved (approved/aborted) |
| `[RETRY     ]` | User-initiated job retry: new Job row created |
| `[SUPERSEDE ]` | Old job row marked superseded after a retry |
| `[WATCHDOG  ]` | Job exceeded `max_job_duration_seconds`; timeout checkpoint raised |

---

## Adding a new migration

```bash
docker compose exec dispatcher alembic revision --autogenerate -m "your description"
docker compose exec dispatcher alembic upgrade head
```

---

## Planned next work

- `security_auditor` agent (v2): standalone SAST + OWASP agent after `reviewer_backend`
- `performance_engineer` agent (v2): hot-path analysis for LLM routes, SSE streaming, scheduler loop
- Rate limiting on endpoints that trigger LLM calls

---

## Architecture diagram

Open `architecture.html` in a browser for a full visual map of the stack.
