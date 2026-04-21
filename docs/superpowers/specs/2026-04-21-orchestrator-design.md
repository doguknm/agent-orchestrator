# Multi-Agent Software Development Orchestrator — Design Spec

**Date:** 2026-04-21  
**Status:** Approved  

---

## Section 1 — Monorepo Layout & Service Architecture

### Monorepo Structure

```
myProjectTeam/
├── apps/
│   ├── dispatcher/          # FastAPI orchestration backend
│   │   ├── app/
│   │   │   ├── main.py
│   │   │   ├── models.py        # SQLModel ORM definitions
│   │   │   ├── scheduler.py     # DAG job scheduler loop
│   │   │   ├── dispatcher.py    # Agent execution engine
│   │   │   ├── sse.py           # SSE event streaming
│   │   │   └── routes/
│   │   │       ├── runs.py      # POST /runs, GET /runs/{id}
│   │   │       ├── jobs.py      # GET /runs/{id}/jobs
│   │   │       └── sse.py       # GET /runs/{id}/stream
│   │   ├── alembic/
│   │   ├── pyproject.toml
│   │   └── Dockerfile
│   └── frontend/            # Next.js 14 App Router UI
│       ├── src/
│       │   ├── app/
│       │   │   ├── page.tsx         # Task submission form
│       │   │   ├── runs/[id]/
│       │   │   │   └── page.tsx     # Live run view
│       │   │   └── layout.tsx
│       │   ├── components/
│       │   │   ├── TaskForm.tsx
│       │   │   ├── RunView.tsx
│       │   │   ├── JobCard.tsx
│       │   │   └── SSEStream.tsx
│       │   └── lib/
│       │       └── api.ts
│       ├── package.json
│       └── Dockerfile
├── packages/
│   ├── agents/              # Agent prompt markdown files
│   │   ├── planner.md
│   │   ├── project-manager.md
│   │   ├── solution-designer.md
│   │   ├── database-architect.md
│   │   ├── backend-developer.md
│   │   ├── frontend-developer.md
│   │   ├── tester.md
│   │   ├── debugger.md
│   │   ├── reviewer-backend.md
│   │   ├── reviewer-frontend.md
│   │   └── devops.md
│   ├── rag/                 # Standalone RAG pipeline
│   │   ├── ingest.py        # Docling → markdown → ChromaDB
│   │   ├── vector_store.py  # ChromaDB PersistentClient wrapper
│   │   ├── github_fetcher.py
│   │   └── context_builder.py
│   └── prompts/             # Shared prompt utilities
│       ├── prompt_builder.py
│       ├── context_formatter.py
│       └── token_counter.py
├── docker-compose.yml
├── pnpm-workspace.yaml
├── .env.example
└── CLAUDE.md
```

### Services (Docker Compose)

| Service    | Image               | Port  | Purpose                                    |
|------------|---------------------|-------|--------------------------------------------|
| postgres   | postgres:16-alpine  | 5432  | Job queue, run state, SSE events           |
| ollama     | ollama/ollama       | 11434 | Local LLM inference (codellama, llama3.1)  |
| dispatcher | custom (Dockerfile) | 8000  | FastAPI orchestration + scheduler          |
| frontend   | custom (Dockerfile) | 3000  | Next.js task submission + live run view    |

**Volumes:** `pg_data`, `ollama_data`, `chroma_data` (mounted into dispatcher for ChromaDB).  
ChromaDB runs as `PersistentClient` inside the dispatcher container — not a separate service.

---

## Section 2 — Agent Roles & DAG Orchestration

### Agent Roster

| Role                | Model                  | Purpose                                                                 |
|---------------------|------------------------|-------------------------------------------------------------------------|
| `project_manager`   | claude-haiku-4-5       | Runs before DAG; clarifies task with user; produces brief for planner  |
| `planner`           | claude-sonnet-4-6      | Reads PM brief; produces DAG of subtasks as JSON                       |
| `solution_designer` | claude-sonnet-4-6      | Architecture design, API contracts, ADRs, Mermaid diagram              |
| `database_architect`| claude-haiku-4-5       | SQLModel schema, indexes, Alembic migration outline                    |
| `backend_developer` | ollama/codellama:13b   | FastAPI routes, services, Python scripts, packages/rag, packages/prompts |
| `frontend_developer`| claude-sonnet-4-6      | Next.js components, pages, hooks, SSE EventSource                      |
| `tester`            | ollama/codellama:13b   | pytest + pytest-asyncio (backend); Jest/Vitest (frontend)              |
| `debugger`          | ollama/codellama:13b   | Reads failing tests, finds root cause, writes minimal fix              |
| `reviewer_backend`  | claude-sonnet-4-6      | Code quality + OWASP Top 10 security audit (composes security-auditor) |
| `reviewer_frontend` | ollama/codellama:13b   | TypeScript, Next.js 14, Tailwind, accessibility, performance           |
| `devops`            | claude-haiku-4-5       | Two-mode: early risk assessment + late Docker/K8s/CI/CD/observability  |

### DAG Rules

1. `project_manager` runs before planner (HumanInputNode pause if brainstorm enabled).
2. `solution_designer` always runs first in the DAG (no dependencies).
3. `database_architect` depends on `solution_designer`.
4. `backend_developer` depends on `database_architect`.
5. `frontend_developer` depends on `solution_designer` (parallel to database/backend).
6. `tester` depends on the developer agent it tests.
7. `reviewer_backend` depends on `backend_developer`.
8. `reviewer_frontend` depends on `frontend_developer`.
9. `debugger` depends on `tester` — only added when fixing is explicitly required.
10. `devops` (late) depends on all developer agents.
11. `devops` (early, conditional) depends on `solution_designer`, runs before `database_architect` and `backend_developer`.

### Two-Mode DevOps Node

**Early node** is added when the task involves any of: database-heavy operations, LLM calls, file uploads, SSE connections, external API integrations, significant concurrency, or security-sensitive changes.

**Early node output** (`risk_assessment` JSON) feeds into `database_architect` and `backend_developer` as constraints via `depends_on`. Those agents read `constraints_for_developers` before designing.

**Late node** always runs. Produces Docker Compose, K8s manifests, CI/CD pipeline with SAST (Trivy + Bandit + ESLint security), Grafana dashboards, Prometheus alert rules, and pruning cron jobs — all sized to risk report estimates.

### LLM Routing

Two modes selectable at task submission:

- **Manual**: user picks model per agent from dropdown.
- **Auto-route**: dispatcher scores each subtask by complexity (1–5) and estimated tokens, assigns cheapest capable tier:
  - Low (1–2, <2000 tokens) → `ollama/llama3.1:8b`
  - Medium (3, 2000–6000 tokens) → `claude-haiku-4-5`
  - High (4–5, >6000 tokens) → `claude-sonnet-4-6`

### Scheduler

- Polls Postgres every 2 seconds using `FOR UPDATE SKIP LOCKED`.
- Picks up jobs whose `depends_on` are all `completed`.
- Executes agent via `dispatcher.py` — calls LLM API, streams tokens, writes output to `jobs.output`.
- Max concurrency cap to prevent scheduler starvation.

### v2 Planned Agents

- **`security_auditor`**: standalone SAST + OWASP agent, runs after `reviewer_backend`. Will absorb security alert analysis from early devops mode.
- **`performance_engineer`**: runs after reviewers on hot-path changes (LLM routes, SSE, scheduler loop, DB-heavy endpoints). Will absorb server-side operation risk and transaction weight analysis from early devops mode.

---

## Section 3 — RAG Pipeline & Context Ingestion

### packages/rag — Standalone Package

No dependency on external docrag project. Four files implement the full pipeline:

| File                 | Responsibility                                                           |
|----------------------|--------------------------------------------------------------------------|
| `ingest.py`          | Entry point — accepts file path or GitHub URL, routes to correct handler |
| `vector_store.py`    | ChromaDB `PersistentClient` wrapper — upsert, query, delete by source    |
| `github_fetcher.py`  | Clone/fetch repo files, respect `.gitignore`, filter by extension        |
| `context_builder.py` | Query ChromaDB, format top-k chunks as prompt context block              |

### Ingestion Pipeline

```
File / GitHub URL
     ↓
Docling (PDF, DOCX, HTML → Markdown)   ← for uploaded files
     ↓  OR
Raw file reader (Python, TypeScript, Markdown)   ← for source code
     ↓
Chunk (500 tokens, 50 token overlap)
     ↓
Embed (all-MiniLM-L6-v2 via sentence-transformers, local)
     ↓
ChromaDB PersistentClient (chroma_data Docker volume)
```

### GitHub Large Repo Handling

1. `github_fetcher.py` detects repo file count > 70.
2. Indexes only the root `README.md`.
3. `project_manager` agent reads README summary.
4. If `brainstorm_enabled`, triggers `HumanInputNode` — dispatcher pauses and sends SSE `human_input_required` event.
5. Frontend shows pause card asking user which directories to index.
6. User responds → dispatcher resumes → selective indexing of chosen paths.

### Context Injection

`context_builder.py` queries ChromaDB for top-k chunks most relevant to the current agent's task description. Results are formatted as a fenced code block injected into the agent's prompt via `{{context}}` template variable.

---

## Section 4 — Data Model & Job Queue

### Core Tables

**`runs`** — one row per user task submission

| Column           | Type        | Notes                                      |
|------------------|-------------|--------------------------------------------|
| id               | UUID PK     |                                            |
| task_description | TEXT        | Raw user input                             |
| routing_mode     | VARCHAR     | `manual` or `auto_route`                   |
| pm_model         | VARCHAR     | Model selected for project_manager         |
| brainstorm_enabled | BOOLEAN   |                                            |
| status           | VARCHAR     | `pending`, `running`, `completed`, `failed`|
| created_at       | TIMESTAMPTZ |                                            |
| completed_at     | TIMESTAMPTZ | Nullable                                   |

**`jobs`** — one row per DAG node execution

| Column        | Type        | Notes                                        |
|---------------|-------------|----------------------------------------------|
| id            | UUID PK     |                                              |
| run_id        | UUID FK     | → runs.id                                   |
| index         | INTEGER     | DAG node index from planner output           |
| role          | VARCHAR     | Agent role                                   |
| model         | VARCHAR     | Assigned model                               |
| description   | TEXT        | Subtask description (may contain [RISK ASSESSMENT]) |
| depends_on    | INTEGER[]   | Indexes of prerequisite jobs                 |
| status        | VARCHAR     | `pending`, `ready`, `running`, `completed`, `failed` |
| input_context | JSONB       | Merged output from dependency jobs           |
| output        | JSONB       | Agent's structured output                    |
| complexity    | INTEGER     | 1–5, from planner (auto_route only)          |
| estimated_tokens | INTEGER  | From planner (auto_route only)               |
| started_at    | TIMESTAMPTZ | Nullable                                     |
| completed_at  | TIMESTAMPTZ | Nullable                                     |

**`sse_events`** — append-only event log per run

| Column     | Type        | Notes                        |
|------------|-------------|------------------------------|
| id         | BIGSERIAL   |                              |
| run_id     | UUID FK     |                              |
| job_id     | UUID FK     | Nullable (run-level events)  |
| event_type | VARCHAR     | See SSE event types below    |
| payload    | JSONB       |                              |
| created_at | TIMESTAMPTZ |                              |

**`context_sources`** — uploaded files and GitHub repos linked to a run

| Column      | Type    | Notes                                      |
|-------------|---------|--------------------------------------------|
| id          | UUID PK |                                            |
| run_id      | UUID FK |                                            |
| source_type | VARCHAR | `file` or `github`                         |
| source_path | TEXT    | File path or GitHub URL                    |
| indexed_at  | TIMESTAMPTZ | Nullable — set when ingestion completes|

### Indexes

- `jobs(run_id, status)` — scheduler poll
- `jobs(run_id, index)` — dependency resolution
- `sse_events(run_id, id)` — SSE cursor scan
- `context_sources(run_id)` — context lookup

### SSE Event Types

| Event                   | Trigger                                       |
|-------------------------|-----------------------------------------------|
| `run_started`           | Dispatcher begins processing a run            |
| `job_started`           | A job transitions to `running`                |
| `job_token`             | Token streamed from LLM response              |
| `job_completed`         | Job output saved, status → `completed`        |
| `job_failed`            | Agent call failed after retries               |
| `human_input_required`  | PM agent triggers HumanInputNode pause        |
| `run_completed`         | All jobs complete                             |
| `run_failed`            | Any critical job fails and run is aborted     |

### Scheduler Loop

```
every 2s:
  SELECT * FROM jobs
  WHERE status = 'ready'
  FOR UPDATE SKIP LOCKED
  LIMIT {max_concurrency}
  
  → for each job:
      mark status = 'running'
      build input_context from depends_on outputs
      call dispatcher.execute(job)
      on success: mark status = 'completed', write output
      on failure: mark status = 'failed', emit job_failed SSE
```

Orphan recovery: jobs stuck in `running` > 15 min are re-queued (heartbeat timeout). Alerts via `JobQueueStalled` Prometheus rule.

---

## Section 5 — Task Submission UI

### Layout

The task submission page (`/`) has three zones:

1. **Task input** — multiline textarea for task description.
2. **Context sources** — file upload dropzone + GitHub URL input (one or more URLs).
3. **Agent configuration** — always-visible PM section + routing toggle.

### PM Agent Section (always visible)

- **Project Manager model** dropdown: `claude-haiku-4-5` (default), `claude-sonnet-4-6`, `ollama/llama3.1:8b`.
- **Brainstorm toggle**: checkbox — when checked, PM agent interactively brainstorms with user before producing brief. Required for large repo handling.

Rationale: PM always runs first regardless of routing mode. Even in auto-route, user needs to set PM model because PM handles the large-repo HumanInputNode flow.

### Routing Toggle (below PM section)

**Manual mode:**
- One model dropdown per agent role (10 dropdowns).
- Defaults to the model defined in each agent's markdown frontmatter.
- Roles that aren't part of the current DAG are greyed out (set by planner after PM runs).

**Auto-route mode:**
- No per-agent dropdowns visible.
- Single info card explaining tier assignment logic (Low/Med/High).
- Complexity and token estimate shown per job card after planner runs.

### Run View (`/runs/[id]`)

- DAG visualised as a vertical timeline of job cards.
- Each job card shows: role badge, model, status indicator, live token stream (while `running`), output (collapsible, when `completed`).
- `human_input_required` event renders a pause card with a text input for user response — sent back via `POST /runs/{id}/human_input`.
- `run_failed` renders a red banner with the failed job's error detail.

### API Endpoints

| Method | Path                        | Purpose                              |
|--------|-----------------------------|--------------------------------------|
| POST   | `/runs`                     | Submit task, create run + context    |
| GET    | `/runs/{id}`                | Fetch run state + all jobs           |
| GET    | `/runs/{id}/stream`         | SSE stream                           |
| POST   | `/runs/{id}/human_input`    | Resume paused run with user response |
| POST   | `/context/upload`           | Upload file for ingestion            |
| POST   | `/context/github`           | Trigger GitHub repo ingestion        |

---

## Architectural Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Orchestration model | DAG (Postgres-backed) | Clear dependency tracking, parallelism, crash recovery |
| SSE vs WebSocket | SSE | Simpler, HTTP-native, sufficient for one-way token streaming |
| ChromaDB deployment | PersistentClient + named volume | No extra service, embedded in dispatcher |
| RAG embeddings | all-MiniLM-L6-v2 (local) | No API calls, fast, sufficient quality for code context |
| Auth | None (v1) | Internal tool, add auth in v2 when needed |
| DevOps node | Two-mode (early risk + late infra) | Catches operational risks before code is written |
| Coder agent | Removed | Redundant — backend_developer handles general Python; frontend_developer handles general UI |

---

## v2 Roadmap (out of scope for v1)

- `security_auditor` agent: standalone SAST + OWASP, runs after `reviewer_backend`.
- `performance_engineer` agent: runs after reviewers on hot-path changes.
- Authentication layer (JWT or API key).
- Rate limiting on LLM-call routes.
- Multi-tenant run isolation.
