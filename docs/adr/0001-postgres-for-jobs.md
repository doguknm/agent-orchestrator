# ADR 0001 — PostgreSQL for Job State (Not Redis or In-Memory Queue)

**Status:** Accepted  
**Date:** 2024

## Context

The orchestrator needs a place to store Runs and Jobs durably. Options considered: an in-memory queue (simple but volatile), Redis (fast but adds a service dependency), or PostgreSQL (already required for relational data).

## Decision

Use PostgreSQL as the job queue and state store. Jobs and runs are stored in the same Postgres database used for all other relational data.

## Consequences

- **Durability:** Jobs survive container restarts and crashes. The system recovers automatically on the next scheduler tick.
- **Concurrency safety:** `SELECT FOR UPDATE SKIP LOCKED` gives safe concurrent polling without external coordination.
- **Inspectability:** Any engineer can query job state directly with `psql`.
- **Simplicity:** No additional service to operate, monitor, or reason about.
- **Tradeoff:** Postgres polling at 2-second intervals is not sub-second. For this use case (LLM calls that take seconds to minutes), this is acceptable.
