# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project Overview

A multi-agent software development orchestrator. Users submit tasks via a Next.js UI. A Planner AI decomposes them into a DAG of specialist agent Jobs stored in Postgres. A polling scheduler executes ready jobs in parallel, calls the appropriate LLM, and streams tokens to the browser via SSE.

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, TypeScript, Tailwind CSS, shadcn/ui |
| Backend | FastAPI, Python 3.12, SQLModel, asyncpg |
| Database | PostgreSQL 16, Alembic migrations |
| LLM Providers | Anthropic, OpenAI, Google Gemini, Ollama (local) |
| RAG | ChromaDB + sentence-transformers |

## Read First

**`AGENTS.md`** in the repo root is the authoritative architecture reference. Read it before touching the backend. It documents every module, the full data model, the run execution flow, all SSE event types, key architectural decisions, and known gotchas.

## Critical Technical Patterns

### LLM model naming — provider is determined by prefix
```
claude-*          → Anthropic SDK
openai/<model>    → OpenAI SDK
gemini/<model>    → Google Generative AI SDK
ollama/<model>    → Ollama SDK (local, host.docker.internal:11434)
```
`pick_llm_client(model)` in `apps/dispatcher/app/dispatcher.py` does prefix-based routing. Never use a model string that doesn't match one of these patterns.

### Alembic — always use DATABASE_URL, not alembic.ini
`alembic.ini` has a hardcoded `localhost` URL. `alembic/env.py` overrides it from `DATABASE_URL`. Run migrations via `make migrate` (inside the container) or ensure `DATABASE_URL` is set. Never edit `alembic.ini`'s `sqlalchemy.url`.

### Docker volume mount wipes /app
`./apps/dispatcher:/app:cached` replaces everything under `/app` at container start. Python packages are installed to `/packages` at build time so they survive the overlay. Never install packages to `/app` in the Dockerfile.

### Changes to `packages/` do NOT hot-reload — rebuild or manual copy required
`packages/providers/`, `packages/prompts/`, and `packages/rag/` live at `/packages` inside the container, outside the volume mount. Uvicorn's file watcher never sees them. After editing any file in these directories you must either:
- **Rebuild:** `docker compose up -d --build dispatcher` (slow — RAG pulls torch/scipy)
- **Manual copy + reload:** `docker cp <file> myprojectteam-dispatcher-1:/packages/<path>` then `docker compose exec dispatcher sh -c "touch /app/app/main.py"`

Symptom of a stale package: `TypeError: method() takes N arguments but N+1 were given`.

### Datetime must be timezone-naive
Postgres `TIMESTAMP WITHOUT TIME ZONE` columns reject timezone-aware datetimes from asyncpg. Use the `_now()` helper in `models.py` — it calls `.replace(tzinfo=None)`. Never pass `datetime.now(timezone.utc)` directly to a model field.

### agents_dir is relative to /app
`settings.agents_dir = "packages/agents"` resolves to `/app/packages/agents` inside the container. Do not change it to an absolute path without also updating the Dockerfile volume mount.

### New API keys need a container recreate
`config.py` reads keys at import time. Adding a key to `.env` while the container is running requires `docker compose up -d dispatcher` — a restart alone does not reload it.

## Debugging

When the user asks you to examine logs to diagnose an issue, **read log files in `logs/` first** before inspecting code or querying the DB. Key log locations:

| What | Where |
|---|---|
| Planner raw + parsed output | `logs/planner-logs/<run_id>.json` |
| Live dispatcher output | `docker compose logs -f dispatcher` |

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

## Key File Locations

| What | Where |
|---|---|
| FastAPI app entry | `apps/dispatcher/app/main.py` |
| Job executor + LLM routing | `apps/dispatcher/app/dispatcher.py` |
| Scheduler loop | `apps/dispatcher/app/scheduler.py` |
| DB models (Run, Job, SSEEvent) | `apps/dispatcher/app/models.py` |
| Config / env settings | `apps/dispatcher/app/config.py` |
| API routes | `apps/dispatcher/app/routes/` |
| Agent system prompts | `packages/agents/*.md` |
| Prompt builder | `packages/prompts/prompt_builder.py` |
| Frontend API client | `apps/frontend/src/lib/api.ts` |
| Frontend types | `apps/frontend/src/lib/types.ts` |
| Provider hook | `apps/frontend/src/lib/useProviders.ts` |

---

## Behavioral Guidelines

> Adapted from Andrej Karpathy's observations on LLM coding pitfalls.
> Source: https://github.com/forrestchang/andrej-karpathy-skills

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

The test: Every changed line should trace directly to the user's request.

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

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

---

## Plan Format Requirements

Every plan file written during plan mode **must** include the following sections. Add any section that is absent; do not duplicate sections that already exist.

### Required section order

1. `# Title` — action-oriented (e.g., "Fix: ...", "Plan: ...", "Add: ...")
2. `## Context` — why this work is needed, what problem it solves
3. `## Agent Directory` — table of agents used in this plan (see format below)
4. `## Approach` or `## Solution` — high-level strategy
5. `## Step X — [Task]` (one per step, each tagged with responsible agent)
6. `## No-Touch Zones` — areas the user said not to modify (**omit entirely if the user gave no such constraint**)
7. `## Files to Modify` — table or list of files and what changes
8. `## Verification` — numbered checklist to confirm success

### Agent Directory format

Include this section after Context. List every agent that appears in a step.

| Agent | Description | Used for |
|---|---|---|
| Backend Developer | FastAPI routes, Python services, Alembic migrations | [what this plan uses it for] |
| Frontend Developer | Next.js components, hooks, API clients | [what this plan uses it for] |

Choose agents from this project's roster:
Planner, Project Manager, Solution Designer, Backend Developer, Frontend Developer,
Database Architect, DevOps, Debugger, Reviewer Backend, Reviewer Frontend,
Integration Tester, Unit Tester, Documentation Writer, Context Summarizer, Token Inspector.

### Agent tag on each step

Every `## Step X` heading must include the responsible agent on the next line:

```
## Step 1 — Implement API route
**Agent:** Backend Developer
```

If a step requires no specific agent (e.g., a manual verification step), write:
`**Agent:** User / Manual`

### No-Touch Zones format

Only include this section when the user explicitly named areas, files, or modules not to modify.

```
## No-Touch Zones
- `apps/frontend/src/lib/api.ts` — user specified: do not change the API client
- `apps/dispatcher/app/models.py` — user specified: schema is frozen
```

If the user gave no such constraint, omit this section entirely.

---

## Maintenance Obligations

After every development task, apply the following checks before declaring work done:

### 1. Update README.md
Review `README.md` and update it if the task changed any of:
- Visible behavior, new features, or removed features
- Monorepo structure (new files, directories, or packages)
- API endpoints, request/response shapes, or query parameters
- Agent roles, default models, or responsibilities
- Environment variables or configuration options
- Log tags or log file locations
- Make targets or development workflow commands

### 2. Update AGENTS.md
Review `AGENTS.md` and update it if the task changed any of:
- Architecture decisions or rationale
- Data model (Run, Job, SSEEvent, TokenUsage fields or relationships)
- Module responsibilities or file locations
- SSE event types or payloads
- Known gotchas (add a new numbered entry for any new pitfall)
- Run execution flow (step-by-step walkthrough)
- Config settings

### 3. Record recurring problems
If the task **surfaced** or **resolved** a problem that could recur in the future (a pattern, a class of bug, a missed edge case), add an entry to the `## Recurring Problems` section below. Be specific: what triggered it, how it manifested, and what to check first.

### 4. Verify required project files
Before closing any task, confirm these files exist and reflect the current state of the project:
- `CONTRIBUTING.md` — update if the dev workflow, test commands, or setup steps changed
- `CHANGELOG.md` — add an entry under `## [Unreleased]` for every user-visible change
- `ARCHITECTURE.md` — update if service boundaries, data flow, or top-level entities changed
- `docs/adr/` — add a new ADR file if a significant architectural decision was made
- `.github/workflows/ci.yml` — update if new test suites, build steps, or required services were added

These files must also be created when starting a new project before any development begins.

---

## Recurring Problems

A living record of problems that have recurred or are likely to recur. Check this list when diagnosing unexpected behaviour before diving into code.

1. **Planner output truncated → `planner_review` SSE never sent**
   - **Symptoms:** Frontend stays frozen after clicking Plan; no `[REVIEW]` log line; job output is `{"type": "raw", ...}` instead of `{"type": "subtask_list", ...}`.
   - **Root cause:** `max_tokens` cap too low for large planner outputs (5–10 subtasks × ~500 tokens each).
   - **Fix/check:** See `logs/planner-logs/<run_id>.json` for raw output. `LARGE_OUTPUT_ROLES` in `dispatcher.py` sets 8192 for planner/pm/solution_designer/database_architect.
