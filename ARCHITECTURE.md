# Architecture

A high-level overview of the system. For full detail — data model fields, SSE event payloads, numbered gotchas, run execution flow, config settings — see **`AGENTS.md`**.

---

## Overview

A multi-agent software development orchestrator. Users submit a task description via a Next.js UI. A **Planner** AI decomposes the task into a directed acyclic graph (DAG) of specialist agent Jobs stored in PostgreSQL. A polling **Scheduler** executes ready jobs in parallel, calls the appropriate LLM, and streams tokens to the browser via Server-Sent Events.

```
┌─────────────────────────────────────────────────────┐
│  Browser (Next.js 16)                               │
│  ┌────────────┐  ┌──────────────┐  ┌─────────────┐ │
│  │  TaskForm  │  │   RunView    │  │ RunSidebar  │ │
│  │ (submit)   │  │ (SSE stream) │  │ (history)   │ │
│  └─────┬──────┘  └──────┬───────┘  └──────┬──────┘ │
└────────┼────────────────┼─────────────────┼─────────┘
         │ POST /runs     │ GET /runs/{id}/sse│
         ▼                ▼                  │
┌─────────────────────────────────────────────────────┐
│  FastAPI Dispatcher (Python 3.12)                   │
│  ┌──────────────────┐  ┌─────────────────────────┐  │
│  │   API Routes     │  │   Scheduler Loop        │  │
│  │ /runs /jobs /sse │  │ poll every 2s           │  │
│  │ /settings        │  │ FOR UPDATE SKIP LOCKED  │  │
│  └──────────────────┘  └────────────┬────────────┘  │
│                                     │ execute_job()  │
│  ┌──────────────────────────────────▼─────────────┐ │
│  │  Dispatcher Engine                              │ │
│  │  pick_llm_client() → _call_anthropic/_openai/  │ │
│  │                       _call_gemini/_call_ollama │ │
│  └─────────────────────────────────────────────────┘ │
└─────────────────────┬───────────────────────────────┘
                      │
         ┌────────────┼─────────────┐
         ▼            ▼             ▼
    PostgreSQL     ChromaDB      LLM APIs
    (jobs, runs,  (RAG context)  (Anthropic /
     settings)                   OpenAI /
                                  Gemini /
                                  Ollama /
                                  DeepSeek)
```

---

## Service Boundaries

| Service | Technology | Responsibility |
|---|---|---|
| Frontend | Next.js 16, TypeScript, Tailwind | UI, SSE consumer, task submission |
| Dispatcher API | FastAPI, Python 3.12, asyncpg | REST API, job orchestration, LLM calls |
| Scheduler | asyncio loop inside dispatcher | Poll and dispatch ready jobs |
| Database | PostgreSQL 16, Alembic | Durable job/run state |
| Vector store | ChromaDB (in-process) | Per-run RAG context |
| LLM Providers | Anthropic, OpenAI, Gemini, Ollama, DeepSeek, Ollama Cloud | Model inference |

---

## Request Lifecycle

1. **User submits task** — `POST /runs` creates a Run and a `planner` Job immediately.
2. **Scheduler picks up** — Within 2 s, the scheduler finds the `ready` planner job and calls the Planner LLM.
3. **Planner decomposes** — The Planner returns a JSON DAG of subtasks. The scheduler creates one Job row per subtask.
4. **Parallel execution** — The scheduler continuously polls; jobs whose dependencies are all `completed` become `ready` and are dispatched up to `max_concurrent_jobs` at a time.
5. **SSE streaming** — Each LLM token and job state change is written as an `SSEEvent` row and flushed to all connected browser clients via the `/runs/{id}/sse` stream.

---

## Key Design Decisions

| # | Decision | Summary |
|---|---|---|
| [0001](docs/adr/0001-postgres-for-jobs.md) | Postgres for jobs | Durability + `FOR UPDATE SKIP LOCKED` concurrency, no extra service |
| [0002](docs/adr/0002-polling-scheduler.md) | Polling scheduler | Simpler to reason about and test than event-driven dispatch |
| [0003](docs/adr/0003-sse-over-websockets.md) | SSE over WebSockets | Unidirectional stream; works over plain HTTP without upgrade |
| [0004](docs/adr/0004-separate-llm-call-functions.md) | Separate `_call_*` functions | No leaky abstraction; each provider is independently modifiable |
| [0005](docs/adr/0005-model-role-assignment.md) | Model-to-role assignment | GPT-4o for planning/review; Gemini for code generation |
| [0006](docs/adr/0006-chromadb-over-pgvector.md) | ChromaDB over pgvector | In-process, zero extra service at current scale |
| [0007](docs/adr/0007-packages-as-separate-python-packages.md) | Packages as separate pyprojects | Reusable without FastAPI dependency |
| [0008](docs/adr/0008-packages-outside-volume-mount.md) | Packages to `/packages` | Survive the `/app` volume overlay |
| [0009](docs/adr/0009-alembic-database-url-override.md) | Alembic `DATABASE_URL` override | Same migration command works in Docker and on host |
| [0010](docs/adr/0010-post-runs-creates-planner-job.md) | POST /runs creates planner job | Eliminates scheduler race on new runs |
| [0011](docs/adr/0011-token-inspector-non-blocking.md) | Token inspector non-blocking | Advisory feature must never block job execution |

---

## Data Model (Summary)

| Entity | Key Fields |
|---|---|
| `Run` | `id`, `status`, `task`, `pm_model`, `created_at` |
| `Job` | `run_id`, `role`, `status`, `model`, `output`, `retry_of`, `checkpoint_type` |
| `SSEEvent` | `run_id`, `job_index`, `event_type`, `data` |
| `ContextSource` | `run_id`, `filename`, `content` |
| `AppSetting` | `key`, `value` (DB-backed config, editable via `/settings`) |

Full field descriptions, relationships, and constraints: see `AGENTS.md § Data model`.

---

## Monorepo Layout

```
myProjectTeam/
├── apps/
│   ├── dispatcher/          # FastAPI backend
│   │   ├── app/             # Routes, scheduler, dispatcher, models, config
│   │   ├── alembic/         # Schema migrations
│   │   └── tests/           # pytest suite
│   └── frontend/            # Next.js 16 UI
│       └── src/
│           ├── app/         # Next.js pages and layouts
│           ├── components/  # RunView, JobCard, SSEStream, RunSidebar, ...
│           └── lib/         # API client, types, hooks
├── packages/
│   ├── agents/              # Agent system prompts (*.md files)
│   ├── prompts/             # Prompt builder library
│   ├── rag/                 # ChromaDB ingest + retrieval
│   └── providers/           # LLM provider adapters
├── docs/
│   ├── adr/                 # Architecture Decision Records
│   └── wikihow/             # Developer guides
├── AGENTS.md                # Authoritative architecture reference
├── ARCHITECTURE.md          # This file — high-level overview
├── CLAUDE.md                # AI coding assistant guidance
└── docker-compose.yml       # Full-stack local dev environment
```

---

## Full Detail

See **`AGENTS.md`** for:
- Complete data model with all fields and constraints
- Step-by-step run execution flow (15 steps)
- All SSE event types and payloads
- Complete config settings table
- 23+ known gotchas
- Agent roster and prompt structure
- Logging tags reference
