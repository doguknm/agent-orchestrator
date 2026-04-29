# Contributing

## Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (for running the full stack)
- [Node.js 20+](https://nodejs.org/) and [pnpm](https://pnpm.io/) (frontend only)
- [Python 3.12+](https://www.python.org/) (for running backend tests or scripts outside Docker)

---

## Local Setup

```bash
git clone <repo-url>
cd myProjectTeam
cp .env.example .env
# Edit .env and fill in at least one LLM API key
docker compose up -d
```

Frontend dev server (hot reload):
```bash
cd apps/frontend && pnpm install && pnpm dev
```

Apply database migrations after pulling new schema changes:
```bash
make migrate
```

---

## Branch Naming

| Type | Pattern | Example |
|---|---|---|
| Feature | `feat/<slug>` | `feat/deepseek-provider` |
| Bug fix | `fix/<slug>` | `fix/sse-timeout` |
| Documentation | `docs/<slug>` | `docs/adr-routing` |
| Chore / tooling | `chore/<slug>` | `chore/update-deps` |
| Refactor | `refactor/<slug>` | `refactor/scheduler-loop` |

Work on a branch; never commit directly to `main` or `master`.

---

## Commit Messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<optional scope>): <short summary>

feat(dispatcher): add DeepSeek provider
fix(frontend): correct SSE reconnect on 401
docs(agents): update planner role description
chore: bump anthropic SDK to 0.42
```

Types: `feat`, `fix`, `docs`, `chore`, `refactor`, `test`, `perf`.

---

## Running Tests

```bash
# Python backend
make test-dispatcher

# Frontend (vitest)
cd apps/frontend && pnpm test

# RAG package
make test-rag

# Prompts package
make test-prompts
```

Run `make test-dispatcher` before every pull request. CI runs all three suites.

---

## Lint and Format

**Python (backend):**
```bash
cd apps/dispatcher
ruff check .
ruff format --check .
```

Auto-fix:
```bash
ruff check --fix . && ruff format .
```

**TypeScript (frontend):**
```bash
cd apps/frontend
pnpm lint
```

---

## Database Migrations

After changing `apps/dispatcher/app/models.py`:

```bash
# Generate a new migration (inside the running container)
docker compose exec dispatcher alembic revision --autogenerate -m "add_foo_column"

# Apply migrations
make migrate
```

Never edit `alembic.ini`'s `sqlalchemy.url` — `alembic/env.py` reads `DATABASE_URL` from the environment. See `CLAUDE.md` for details.

---

## Adding a New LLM Provider

1. Create `packages/providers/<name>.py` implementing `BaseProvider`.
2. Register it in `packages/providers/registry.py`.
3. Add the API key and base URL to `.env.example` and `apps/dispatcher/app/config.py`.
4. Add the prefix mapping to `pick_llm_client()` in `apps/dispatcher/app/dispatcher.py`.
5. Add a `<provider>/<model>` entry to the frontend model lists in `apps/frontend/src/lib/types.ts`.
6. Rebuild the dispatcher container: `docker compose up -d --build dispatcher`.

---

## Adding a New Agent

1. Create `packages/agents/<role-name>.md` with the agent's system prompt.
2. Add the role to `AGENTS.md` under the agent roster section.
3. Add any role-specific routing logic to the planner prompt if needed.
4. The agent is picked up automatically — no backend code change required.

---

## Pull Request Process

1. Ensure all CI checks pass (pytest, vitest, tsc).
2. Update `README.md`, `AGENTS.md`, and `CHANGELOG.md` as described in `CLAUDE.md`'s Maintenance Obligations.
3. Keep PRs focused — one logical change per PR.
4. Add a brief description of what changed and why.
5. Request review from a maintainer.

---

## Architecture Reference

Read `AGENTS.md` before touching the backend. It documents the data model, SSE event types, execution flow, and 23+ known gotchas. See `ARCHITECTURE.md` for a high-level overview and `docs/adr/` for the rationale behind key design decisions.
