# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [Unreleased]

### Added
- DeepSeek provider: API key config, routing, and fallback support
- Ollama Cloud provider: API key config, routing, and frontend UI
- DeepSeek and Ollama Cloud entries in frontend type definitions and model groups
- Project Manager Model label in settings UI (accessibility improvement)

---

## [0.5.0] — Job Control & Timeout Warnings

### Added
- Manual stop/intercept for running jobs: Stop and Intercept buttons in `JobCard`
- `user_stop` checkpoint type and `STOPPABLE_ROLES` list
- `POST /runs/{run_id}/jobs/{job_index}/stop` endpoint
- `job_timeout_warning` SSE event type
- Job Timeouts settings tab with configurable per-role warning thresholds
- `_timeout_watcher` coroutine for per-job timeout monitoring
- Task registry (`_user_stop_requested`) to distinguish user-stop from shutdown `CancelledError`

### Fixed
- Guard `_maybe_complete_run` against overwriting human-gated run states
- Recover `PlannerReview` panel from job outputs on page load for `awaiting_approval` runs

---

## [0.4.0] — Checkpoint & Provider Resilience

### Added
- Checkpoint system: `tester_failed`, `provider_exhausted`, `user_stop` checkpoint types
- Job timeout watchdog via `asyncio.wait_for` in `dispatch_wrapper`
- Reviewer checkpoint loop with `retry_of is None` guard to prevent infinite retry chains
- `parse_error` checkpoint for non-infrastructure roles
- Token inspector integration: `tokenInspector` package, `/token-inspector` routes, frontend reference
- Token usage tracking: `TokenUsage` table, `actual_tokens` column on jobs, cache token columns
- `UnknownModelStat` tracking for unrecognized model names
- `revision_count` field on jobs for tracking retry depth
- Checkpoint fields (`checkpoint_reason`, `checkpoint_type`) on jobs

### Fixed
- `CancelledError` on container shutdown handled correctly in `dispatch_wrapper`
- Completed jobs guarded against double-processing
- Log UUID formatting fixed

---

## [0.3.0] — Settings, Routing & Run History

### Added
- Settings API: `GET /settings` and `POST /settings` endpoints with DB-backed `AppSetting` table
- Auto-routing mode: model selection based on task role
- Manual advisory routing mode
- Run history sidebar: persistent nav with status dots and 10 s polling
- `GET /runs` list endpoint sorted by `created_at` desc
- Delete run with confirmation modal
- `RunSummary` type and `getRuns()` API function

---

## [0.2.0] — Context & Human Input

### Added
- Human input checkpoint flow
- Context sources: RAG ingest (`packages/rag`) and per-run context retrieval
- `ContextSource` model and `/runs/{id}/context` routes
- `context_summarizer` agent: auto-inserted when dependency payload exceeds threshold
- `POST /runs` creates the planner job immediately (no scheduler race condition)

---

## [0.1.0] — Initial Release

### Added
- Multi-agent orchestrator: Planner decomposes user tasks into a DAG of specialist Jobs stored in Postgres
- Polling scheduler with `SELECT FOR UPDATE SKIP LOCKED` for safe concurrent execution
- SSE streaming: 10 event types (`token`, `job_start`, `job_end`, `run_end`, `planner_review`, `checkpoint_required`, `job_timeout_warning`, `human_input_required`, `error`, `ping`)
- FastAPI backend (`apps/dispatcher`) with SQLModel + asyncpg
- Next.js 16 frontend (`apps/frontend`) with Tailwind CSS and shadcn/ui
- Docker Compose full-stack setup (dispatcher + postgres + frontend)
- Six LLM provider adapters: Anthropic, OpenAI, Google Gemini, Ollama (local), DeepSeek, Ollama Cloud
- Prefix-based provider routing via `pick_llm_client()`
- Agent system prompts as Markdown files in `packages/agents/`
- Alembic migrations for schema management
- RAG package (`packages/rag`) with ChromaDB and sentence-transformers
- Prompt builder package (`packages/prompts`)
