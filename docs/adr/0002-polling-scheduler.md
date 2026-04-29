# ADR 0002 — Polling Scheduler (Not Event-Driven)

**Status:** Accepted  
**Date:** 2024

## Context

Jobs need to be picked up and executed as soon as they are ready. Two approaches: event-driven (jobs emit an event when they transition to `ready`, a listener dispatches immediately) or polling (a loop queries for ready jobs on a fixed interval).

## Decision

Use a polling scheduler that queries `WHERE status='ready' FOR UPDATE SKIP LOCKED` every 2 seconds.

## Consequences

- **Simplicity:** No pub/sub infrastructure, no event broker, no listener registration. The scheduler loop is ~50 lines of straightforward code.
- **Testability:** The polling loop can be run in a test with a mocked clock; event-driven systems require more ceremony.
- **Debuggability:** The scheduler's behavior is fully visible in a single function. No hidden event chains.
- **Latency:** Up to 2 seconds between a job becoming ready and being picked up. Acceptable given LLM jobs take seconds to minutes.
- **Scale ceiling:** Polling does not scale to millions of jobs per second. Not a concern at current scale.
