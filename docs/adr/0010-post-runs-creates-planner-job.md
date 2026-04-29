# ADR 0010 — `POST /runs` Creates the Planner Job Immediately

**Status:** Accepted  
**Date:** 2024

## Context

When a user submits a new run, the planner job needs to be created so the scheduler can pick it up. Originally the scheduler created the planner job on its first tick after finding a new run in `pending` state. This introduced a race condition: a new run would sit in `pending` for up to 2 seconds before any job appeared.

## Decision

`POST /runs` creates the initial planner job synchronously in the same request handler, before returning the response.

## Consequences

- **No scheduler race:** The planner job is visible in `GET /runs/{id}/jobs` immediately after the POST response. The frontend can start polling job state without waiting for the scheduler's first tick.
- **Simpler scheduler:** The scheduler only needs to handle jobs that are already in the database — it does not need logic for "first job creation."
- **Tradeoff:** The POST handler now does two things: create the run row and create the first job row. This is a minor violation of single-responsibility, accepted because the coupling is intentional and documented.
