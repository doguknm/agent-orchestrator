# ADR 0005 — Model-to-Role Assignment Strategy

**Status:** Accepted  
**Date:** 2024

## Context

Different LLM models have different strengths. The orchestrator uses multiple specialist agents for a single run. Assigning the same model to all roles is simple but leaves performance on the table.

## Decision

Default assignments: OpenAI GPT-4o for planning/review roles (planner, project_manager, reviewer_backend, reviewer_frontend, solution_designer, database_architect); Google Gemini 2.5 Pro for code-generation roles (backend_developer, frontend_developer). Users can override per-role via the Settings UI.

## Consequences

- **Quality:** Empirically, GPT-4o performs better at strategic decomposition and architectural reasoning. Gemini 2.5 Pro performs better at precise code generation. Using each where it excels improves output quality.
- **Cost:** Role-based routing uses the cheaper model where the task warrants it, reducing cost without sacrificing quality.
- **Configurability:** The Planner assigns models in its prompt; users can override via `agent_models` in the run request or via Settings.
- **Tradeoff:** Default assignments require empirical validation and may change as model versions update.
