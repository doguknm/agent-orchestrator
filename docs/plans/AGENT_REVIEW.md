# Agent System Review & Improvement Analysis

## Overview

This document captures a comparative analysis of the myProjectTeam multi-agent system against best practices from the [claude-code-best-practice](https://github.com/shanraisshan/claude-code-best-practice) repository. It serves as a permanent reference for architectural decisions, identified gaps, and the improvement roadmap.

---

## 1. Agent Summary Table

| Agent | Role | Model | Temp | Max Tokens | Output Schema | DAG Position |
|---|---|---|---|---|---|---|
| **project_manager** | Orchestrator | openai/gpt-4o-mini | 0.4 | 2048 | `human_input_request` / `brief` | Optional first node |
| **planner** | Orchestrator | openai/gpt-4o | 0.3 | 4096 | `subtask_list` | Always first (or after PM) |
| **solution_designer** | Support | openai/gpt-4o | 0.3 | 4096 | `architecture_design` | After planner, no deps |
| **database_architect** | Developer | gemini/gemini-2.5-pro | 0.2 | 4096 | `schema_design` | After solution_designer |
| **backend_developer** | Developer | gemini/gemini-2.5-pro | 0.2 | 8192 | `code_output` | After database_architect |
| **frontend_developer** | Developer | gemini/gemini-2.5-pro | 0.4 | 8192 | `code_output` | Parallel to backend |
| **tester** *(deprecated)* | Support | gemini/gemini-2.0-flash | 0.1 | 8192 | `test_output` | After implementers |
| **unit_tester** *(new)* | Support | gemini/gemini-2.0-flash | 0.1 | 4096 | `unit_test_output` | After implementers, parallel |
| **integration_tester** *(new)* | Support | gemini/gemini-2.5-pro | 0.2 | 8192 | `integration_test_output` | After implementers, parallel |
| **debugger** | Support | gemini/gemini-2.5-pro | 0.2 | 4096 | `patch_output` | After failing tester |
| **reviewer_backend** | Reviewer | openai/gpt-4o | 0.2 | 4096 | `review_result` | After backend_developer |
| **reviewer_frontend** | Reviewer | openai/gpt-4o *(was gpt-4o-mini)* | 0.2 | 4096 | `review_result` | After frontend_developer |
| **devops** | Developer | openai/gpt-4o-mini | 0.2 | 4096 | `risk_assessment` / `code_output` | Early (after SD) + Late (after all devs) |
| **context_summarizer** *(new)* | Utility | gemini/gemini-2.0-flash | 0.1 | 2048 | `context_summary` | Auto-inserted when deps > 15KB |
| **documentation_writer** *(new)* | Support | openai/gpt-4o-mini | 0.3 | 8192 | `documentation_output` | Final node, optional |

---

## 2. Cross-Cutting Patterns

### Model Assignment Strategy

| Category | Provider | Rationale |
|---|---|---|
| Strategic reasoning (Planner, Solution Designer, Reviewers, PM, DevOps) | OpenAI (gpt-4o / gpt-4o-mini) | Better at decomposition, architectural reasoning, code review |
| Precise code generation (Backend Dev, Frontend Dev, DB Architect, Debugger) | Gemini (2.5-pro) | Better at precise, large code generation |
| Deterministic/fast tasks (Tester, Context Summarizer) | Gemini (2.0-flash) | Speed + low cost for formulaic work |

### Temperature Philosophy

- **0.1** — Most deterministic: unit_tester, context_summarizer
- **0.2** — Deterministic: debugger, reviewers, DB architect, backend developer, integration_tester, devops
- **0.3** — Slightly creative: planner, solution_designer, documentation_writer
- **0.4** — Exploratory: project_manager, frontend_developer

### Karpathy Principles (Consistent Across All Agents)

Every agent embodies: **minimum viable output, no speculative work, correctness over cleverness, surgical changes only.**

- Planner: "Minimum nodes that solve the problem. Nothing speculative."
- Solution Designer: "Simplicity first — no abstractions for single-use code."
- Backend Developer: "No error handling for impossible scenarios."
- Debugger: "No new abstractions. Surgical changes only."
- Reviewers: "No hypothetical vulnerabilities."

### Runtime Context Injection

All agents receive two template placeholders at execution time:
- `{{task_description}}` — the user's task or a standard instruction
- `{{dependencies_output}}` — JSON outputs from all upstream jobs, keyed `job_0`, `job_1`, etc.

The dispatcher's `prompt_builder` does simple string substitution before the LLM call.

### Output Schema Convention

Every output JSON has a `type` field identifying the schema:

```
subtask_list → planner
brief / human_input_request → project_manager
architecture_design → solution_designer
schema_design → database_architect
code_output → backend_developer, frontend_developer, devops (late)
unit_test_output → unit_tester
integration_test_output → integration_tester
patch_output → debugger
review_result → reviewer_backend, reviewer_frontend
risk_assessment → devops (early)
context_summary → context_summarizer
documentation_output → documentation_writer
```

---

## 3. Gaps Identified Per Agent

### Planner
- **Gap:** Nothing stops it from hallucinating new role names not in the available list. A `documentation_generator` invented by the model would cause the dispatcher to fail.
- **Gap:** No complexity scoring rubric (1–5 is subjective; no examples).
- **Gap:** No guidance for trivial tasks that shouldn't spawn a full DAG.
- **Fixed:** Added explicit role allowlist to prompt.

### Project Manager
- **Gap:** No handling for conflicting user answers across multi-turn Q&A.
- **Gap:** Large repos (>500 files) have no guidance on how much to digest.
- **Gap:** No timeout on brainstorm loop — can hang indefinitely.

### Solution Designer
- **Gap:** No examples of good vs. poor ADRs.
- **Gap:** C4 diagram is optional but criteria for inclusion are undefined.
- **Gap:** Nothing prevents scope creep (e.g., designing microservices for a simple CRUD task).

### Database Architect
- **Gap:** JSONB column guidance is sparse.
- **Gap:** No partition strategy for large append-only tables (jobs, sse_events).
- **Gap:** Rollback scripts mentioned but format undefined.
- **Fixed:** Added quantitative thresholds (index coverage, hot row definitions).

### Backend Developer
- **Gap:** Circuit breaker reset strategy undefined (what's the cooldown period?).
- **Gap:** SSE reconnection handling absent — should backend replay tokens on reconnect?
- **Gap:** No guidance on connection pool sizing.
- **Gap:** Memory pressure from concurrent LLM streams not mitigated.

### Frontend Developer
- **Gap:** "Visually distinctive" is subjective — no rubric.
- **Gap:** SSE hook reconnection strategy vague (backoff? max attempts?).
- **Gap:** DAG visualizer library not specified.
- **Gap:** Large streamed content rendering unaddressed (virtual scroll?).

### Tester (deprecated → split)
- **Gap:** Mixed concerns — unit, integration, E2E in one agent caused unfocused output.
- **Gap:** Coverage threshold undefined (what % is acceptable?).
- **Gap:** Test database setup strategy unspecified.
- **Fixed:** Split into `unit_tester` + `integration_tester` with clear scope boundaries.

### Debugger
- **Gap:** "Find root cause not symptom" is advice, not a technique — no diagnostic flowchart.
- **Gap:** Race condition debugging underdeveloped.
- **Gap:** If 10 tests fail from one root cause, no guidance on scope of fix.

### Reviewer Backend
- **Gap:** Security posture assessment criteria undefined (what makes it "strong" vs "acceptable"?).
- **Gap:** LLM prompt injection covered but no concrete mitigation example.
- **Gap:** Circuit breaker reset strategy not checked in review.
- **Fixed:** Now triggers revision feedback loop when verdict is `request_changes`.

### Reviewer Frontend
- **Gap:** Model was `gpt-4o-mini` — insufficient for nuanced code review.
- **Gap:** "No unnecessary re-renders" is vague — no detection strategy.
- **Gap:** Hydration mismatches not in review checklist.
- **Fixed:** Model upgraded to `gpt-4o`. Now triggers revision feedback loop.

### DevOps
- **Gap:** Risk severity thresholds were qualitative (vague words like "high risk").
- **Gap:** Two-mode design in one file creates implicit complexity.
- **Gap:** Autovacuum configuration under-specified.
- **Fixed:** Added numeric thresholds for all risk dimensions.

---

## 4. Best Practices Applied from claude-code-best-practice Repo

| Best Practice | Applied In This Plan |
|---|---|
| **Agent specialization over generalization** | Split `tester` into `unit_tester` + `integration_tester` |
| **Separate context windows for uncorrelated judgment** | Reviewer → developer feedback loop (second reviewer sees fresh context) |
| **Fail-closed guardrails** | Context contract on every agent; context_summarizer prevents silent truncation |
| **Explicit role allowlist** | Planner updated with exact list of valid role names |
| **Concrete examples in prompts** | Added `## Example` section to priority agents |
| **Model selection per role** | Frontend Reviewer upgraded to gpt-4o; context_summarizer uses Flash |
| **Quantitative verification thresholds** | DevOps risk thresholds are now numeric |
| **Verification-driven development** | Reviewer → developer revision loop adds one quality pass |
| **Progressive pipeline complexity** | Context summarizer auto-inserted only when needed (>15KB) |
| **Final synthesis agent** | documentation_writer produces human-readable output at end of DAG |

### Best Practices Identified but Not Yet Implemented (Future Work)

| Practice | Status | Notes |
|---|---|---|
| DAG validator agent | Not implemented | Would catch Planner hallucinations before jobs start |
| Migration validator agent | Not implemented | Would test DB migrations against a test DB before Backend Dev runs |
| Code linter agent | Not implemented | Would catch syntax errors before Tester runs |
| Parallel security auditor | Not implemented | Separate context window from backend reviewer for OWASP-only focus |
| Multi-turn reviewer iteration (>1 pass) | Intentionally limited | One revision pass chosen; more passes add complexity |
| Quantitative coverage thresholds | Not implemented | Tester agents don't enforce a minimum coverage % |

---

## 5. Improvement Roadmap

### Implemented in This Plan
1. ✅ Create this review document
2. ✅ Split `tester` → `unit_tester` + `integration_tester`
3. ✅ Improve all agent prompts (context contracts, examples, model fix, risk thresholds)
4. ✅ Add `context_summarizer` agent with dispatcher auto-injection
5. ✅ Add `documentation_writer` as optional final DAG node
6. ✅ Add reviewer → developer feedback loop (one revision pass)

### Recommended Next Steps (Future)
1. Add `dag_validator` agent — run immediately after Planner, check for cycles and unknown roles
2. Add `migration_validator` agent — run after DB Architect, apply migrations to a test DB
3. Add `code_linter` agent — run after each Developer, catch import/syntax errors before Tester
4. Add `security_auditor` agent — separate from `reviewer_backend`, OWASP-only focus with fresh context
5. Split `devops` into `risk_assessor` + `infra_generator` as fully separate agent files
6. Add quantitative coverage enforcement to `unit_tester` (fail if estimated coverage < 70%)

---

## 6. DAG Topology After Improvements

```
[project_manager] (optional, brainstorm mode)
         ↓
    [planner]
         ↓
  [solution_designer]
    ↙            ↘
[db_architect]  [frontend_developer] ──────────────────────────────────┐
    ↓                  ↓                                                │
[backend_developer]    │                                                │
    ↓       ↘          │                                                │
    │    [devops-early] (optional risk assessment)                      │
    │                  │                                                │
    ├──────────────────┤                                                │
    ↓                  ↓                                                │
[unit_tester]  [integration_tester]  (parallel)                        │
    ↓                  ↓                                                │
[debugger] (if tests fail)                                             │
                                                                        │
[reviewer_backend] ←── backend_developer output                         │
    ↓ (if request_changes)                                              │
[backend_developer v2] ←── revision pass                               │
    ↓                                                                   │
[reviewer_backend v2] (final pass)                                      │
                                                                        │
[reviewer_frontend] ←── frontend_developer output ──────────────────── ┘
    ↓ (if request_changes)
[frontend_developer v2] ←── revision pass
    ↓
[reviewer_frontend v2] (final pass)

[context_summarizer] ←── auto-inserted when deps_output > 15KB

[devops-late] ←── depends on all developers
    ↓
[documentation_writer] (optional, final node)
```

---

*Document created: 2026-04-23. Update this file whenever new agents are added or architectural decisions change.*
