# ADR 0008 — Python Packages Installed to `/packages` (Not `/app`)

**Status:** Accepted  
**Date:** 2024

## Context

The Docker Compose dev setup mounts `./apps/dispatcher` to `/app` inside the container so that code changes are reflected immediately (hot reload). The `packages/` directory is not part of this mount. Python packages need to be installed somewhere that survives the volume overlay.

## Decision

The Dockerfile installs all Python packages to `/packages` at build time, not to `/app`. The volume mount `./apps/dispatcher:/app:cached` replaces `/app` but leaves `/packages` untouched.

## Consequences

- **Hot reload for app code:** Changes to `apps/dispatcher/app/` are reflected immediately via the volume mount and uvicorn's file watcher.
- **Package survival:** `packages/rag`, `packages/prompts`, and `packages/providers` survive the volume overlay because they are installed outside `/app`.
- **Tradeoff:** Changes to `packages/` do NOT hot-reload. After editing a package file you must either rebuild the image (`docker compose up -d --build dispatcher`) or manually copy the file and trigger a reload. See `CLAUDE.md` for the exact commands.
