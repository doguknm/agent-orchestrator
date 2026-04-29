# ADR 0009 — Alembic `env.py` Overrides `sqlalchemy.url` from `DATABASE_URL`

**Status:** Accepted  
**Date:** 2024

## Context

`alembic.ini` contains a `sqlalchemy.url` pointing to `localhost:5432` for running migrations from the host machine during development. Inside Docker, the database hostname is `postgres` (the service name in docker-compose.yml), not `localhost`. Two different URL values are needed for two different execution contexts.

## Decision

`alembic/env.py` reads `DATABASE_URL` from the environment and overrides `alembic.ini`'s `sqlalchemy.url` when the variable is present. `alembic.ini` retains its localhost URL as a fallback for host-based development.

## Consequences

- **Context-independent migrations:** `make migrate` works inside Docker (reads `DATABASE_URL=postgresql://postgres:5432/...`); running `alembic upgrade head` on the host also works (uses the localhost fallback).
- **Single source of truth for Docker:** `DATABASE_URL` is the canonical connection string in the container environment.
- **Tradeoff:** `alembic.ini`'s `sqlalchemy.url` must never be edited — it is intentionally hardcoded. This is a known confusion point documented in `AGENTS.md` as gotcha #1.
