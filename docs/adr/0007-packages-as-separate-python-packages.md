# ADR 0007 — RAG and Prompts as Separate Python Packages

**Status:** Accepted  
**Date:** 2024

## Context

The RAG and prompt-building logic could live inside `apps/dispatcher/app/` as modules, or in separate installable packages under `packages/`.

## Decision

`packages/rag/` and `packages/prompts/` are independent Python packages with their own `pyproject.toml` and test suites, installed into the container at `/packages`.

## Consequences

- **Reusability:** A future CLI tool or second service can import these packages without depending on FastAPI or the database layer.
- **Testability:** Each package has its own test suite that runs independently of the dispatcher.
- **Isolation:** Changes to RAG logic do not require touching dispatcher code.
- **Tradeoff:** Changes to these packages do not hot-reload via the volume mount (see ADR 0008). Developers must rebuild the container or manually copy files after edits. This is documented as a known gotcha in `AGENTS.md`.
