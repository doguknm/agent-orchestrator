# ADR 0011 — Token Inspector Is Non-Blocking by Design

**Status:** Accepted  
**Date:** 2024

## Context

The token inspector records token usage, injects budget context into agent prompts, and emits warnings when thresholds are exceeded. It operates on every job in every run. If it raises an exception, it could block job execution or fail entire runs.

## Decision

Every token inspector operation (recording, injection, querying, warning emission) is wrapped in `try/except`. On any error, the inspector logs at `WARNING` or `ERROR` level and continues. The feature never prevents a job from starting, a job from completing, or a run from finishing.

## Consequences

- **Resilience:** Token inspector bugs or infrastructure failures (e.g. Token Inspector service unavailable) never cascade into run failures.
- **Advisory semantics:** Token budget reports are advisory — they inform the user but do not gate execution.
- **Silent degradation:** When the inspector fails, `token_budget_report` in the `planner_review` SSE event is `null`. The frontend handles both the populated and null cases.
- **Tradeoff:** Errors in the token inspector are easy to miss if log monitoring is not in place. Warnings are emitted at `WARNING` level; errors at `ERROR` level. Monitor these in production.
