 Plan: Agent System Improvements

 Context

 Based on a comparative analysis of the claude-code-best-practice repo against the current 11-agent system, five targeted
 improvements were selected:
 1. Create a reference document capturing the full analysis
 2. Split tester into unit_tester + integration_tester for parallel, focused execution
 3. Improve all existing agent prompts (examples, context contracts, thresholds, model fix)
 4. Add context_summarizer agent injected automatically for large dependency payloads
 5. Add documentation_writer as a final DAG node
 6. Add reviewer → developer feedback loop (one revision pass)

 No unit tests for every small change — only integration-level verification at the end.

 ---
 Step 1 — Create Agent Review Document

 New file: Plans/AGENT_REVIEW.md

 Capture the full brainstorm analysis as a permanent reference:
 - Summary table of all agents (role, model, temp, max_tokens, output schema, position)
 - Cross-cutting patterns (model assignment strategy, Karpathy principles, output schema pattern)
 - Gaps identified per agent (what's missing or vague, failure modes)
 - Improvement roadmap (what was implemented in this plan vs. future work)
 - Best practices from claude-code-best-practice repo that apply to this system

 ---
 Step 2 — Split Tester Agent

 New files

 - packages/agents/unit-tester.md — unit tests + mocks only, fast
 - packages/agents/integration-tester.md — real DB tests, SSE stream validation, async patterns

 unit-tester.md spec

 - model: gemini/gemini-2.0-flash (fast, deterministic, temperature 0.1)
 - max_tokens: 4096
 - scope: unit tests with mocks/stubs only. No DB, no network, no filesystem.
 - frameworks: pytest + unittest.mock (Python), Vitest + @testing-library/react (TS)
 - output_schema: unit_test_output — { type, files: [{path, content, test_count, covers}], coverage_report }
 - context contract: "Expects dependencies_output < 30KB. If larger, process first 30KB and note truncation."
 - depends_on: developer agent(s) that produced code
 - Add one concrete example: show sample code input → expected test file output (pytest async test)

 integration-tester.md spec

 - model: gemini/gemini-2.5-pro (complex setup logic, temperature 0.2)
 - max_tokens: 8192
 - scope: DB integration tests (real Postgres via pytest fixtures), SSE event sequence validation, async end-to-end flows, API route
  tests via TestClient
 - test patterns: transaction rollback per test, factory functions, fixtures for DB state, FOR UPDATE SKIP LOCKED behavior tests
 - output_schema: integration_test_output — same structure as unit_test_output but type: integration_test_output
 - context contract: same as unit_tester
 - Add one concrete example: show a scheduler job test with real DB + mock LLM provider

 Remove tester.md

 - Delete packages/agents/tester.md (or rename to tester.md.deprecated to preserve history)
 - Update planner.md to replace tester role with unit_tester and integration_tester

 Planner DAG rule update

 Replace: "tester depends on its implementer"
 With:
 - unit_tester depends on its implementer (runs in parallel with integration_tester)
 - integration_tester depends on its implementer (runs in parallel with unit_tester)
 - debugger depends on whichever tester produced failing tests

 ---
 Step 3 — Improve Existing Agent Prompts

 Apply these changes to every agent that needs them:

 3a. Add context-size contracts (ALL agents)

 Add at top of "## Your Task" section in every agent:
 **Context contract:** I expect `{{dependencies_output}}` to be under 20KB.
 If the injected context is larger, I will process the first 20KB and
 append a note: "[CONTEXT TRUNCATED — summarizer agent recommended]".
 Agents: solution-designer, database-architect, backend-developer, frontend-developer,
 reviewer-backend, reviewer-frontend, devops, debugger

 3b. Add one concrete example per agent

 Each agent gets a new ## Example section (before ## Your Task) showing:
 - Sample {{dependencies_output}} input (abbreviated, ~10 lines)
 - Expected output structure (abbreviated, shows key fields filled)

 Priority agents to add examples to:
 - planner.md — sample PM brief → subtask_list DAG
 - solution-designer.md — sample brief → architecture_design
 - database-architect.md — sample architecture → schema_design with SQLModel class
 - backend-developer.md — sample schema → one route + one service function
 - reviewer-backend.md — sample code with a bug → finding with severity + fix

 3c. Fix Frontend Reviewer model

 File: packages/agents/reviewer-frontend.md
 Change frontmatter: model: openai/gpt-4o-mini → model: openai/gpt-4o
 Rationale: code review requires the same reasoning depth as backend review.

 3d. Add quantitative risk thresholds to DevOps (early mode)

 File: packages/agents/devops.md
 Replace vague risk descriptions with numeric thresholds:
 - LLM memory: >4GB per concurrent call = CRITICAL, 2-4GB = HIGH, <2GB = OK
 - Job queue: >100 rows scanned per 2s tick = scheduler pressure
 - Connection pool: >80% utilization at peak = HIGH risk
 - SSE connections: >500 concurrent = HIGH, >1000 = CRITICAL
 - Write amplification: >10 DB writes per user action = HIGH
 - Hot row threshold: >50 concurrent updates to same row = HIGH

 3e. Add role validation list to Planner

 File: packages/agents/planner.md
 Add explicit instruction with the exact allowed role names:
 IMPORTANT: Only use these exact role names. Never invent new ones:
 solution_designer, database_architect, backend_developer, frontend_developer,
 unit_tester, integration_tester, debugger, reviewer_backend, reviewer_frontend,
 devops, context_summarizer, documentation_writer

 ---
 Step 4 — Add context_summarizer Agent

 New file: packages/agents/context-summarizer.md

 - model: gemini/gemini-2.0-flash (fast, cheap)
 - temperature: 0.1
 - max_tokens: 2048
 - purpose: Compress large {{dependencies_output}} payloads into structured summaries without losing decision-critical information
 - output_schema: context_summary — { type, original_size_kb, summary_by_job: { job_0: { type, key_decisions: [], key_outputs: [],
 omitted: [] }, ... } }
 - rules: Never omit schema definitions, API contracts, file paths, or security findings. Omit verbose prose, repeated boilerplate,
 and raw code bodies (keep signatures only).
 - context contract: "Expects dependencies_output > 15KB. Will summarize to under 5KB."

 Dispatcher integration — apps/dispatcher/app/dispatcher.py

 In _inject_input_contexts(), before serializing dependencies into a job's input_context:
 1. Measure the size of serialized dependencies_output JSON
 2. If size > CONTEXT_SUMMARIZER_THRESHOLD_KB (default: 15, from config):
   - Check if a context_summarizer job already exists for this set of dependencies
   - If not: create a new context_summarizer job with those dependencies as its inputs, set downstream job to pending (waiting on
 summarizer)
   - If yes and completed: use summarizer's context_summary output instead of raw outputs
 3. Add CONTEXT_SUMMARIZER_THRESHOLD_KB to apps/dispatcher/app/config.py

 Routing table update — apps/dispatcher/app/agent_routing.py

 Add context_summarizer to ROUTING_TABLE:
 "context_summarizer": {"strong": "gemini/gemini-2.0-flash", "fallback": "gemini/gemini-2.0-flash"}

 ---
 Step 5 — Add documentation_writer Agent

 New file: packages/agents/documentation-writer.md

 - model: openai/gpt-4o-mini (writing task, not reasoning)
 - temperature: 0.3
 - max_tokens: 8192
 - purpose: Final DAG node that reads all developer and architecture outputs and produces: OpenAPI-style API reference, README with
 setup instructions, deployment guide
 - output_schema: documentation_output — { type, files: [{path, content, description}] }
   - README.md — what the project does, tech stack, how to run locally
   - docs/api-reference.md — endpoint list from backend_developer output
   - docs/deployment.md — from devops infra_generator output (if present)
 - depends_on: backend_developer, frontend_developer (reads their code_output)
 - context contract: "Expects dependencies_output < 40KB. Will process first 40KB if larger."
 - Add example: sample code_output → README.md snippet

 Planner DAG rule update

 Add: "documentation_writer runs last, depends on backend_developer and frontend_developer. Optional — include only when task
 involves generating a deployable application."

 Routing table update

 Add documentation_writer to ROUTING_TABLE:
 "documentation_writer": {"strong": "openai/gpt-4o-mini", "fallback": "gemini/gemini-2.0-flash"}

 ---
 Step 6 — Reviewer → Developer Feedback Loop

 Logic

 When a reviewer job (reviewer_backend or reviewer_frontend) completes with verdict: request_changes:
 1. Dispatcher checks job.revision_count (new field, default 0)
 2. If revision_count < 1: spawn a new developer job (same role as the original developer)
   - input_context contains: original developer's code_output + reviewer's findings list
   - revision_count = 1 on the new job (prevents infinite loop)
   - depends_on: [reviewer_job_index]
 3. After new developer job completes, spawn a new reviewer job (same role)
   - This second reviewer is the final pass — its verdict is accepted regardless
 4. If revision_count >= 1 on the developer job: skip — second reviewer verdict is final

 Database changes

 File: apps/dispatcher/app/models.py
 Add revision_count: int = 0 field to the Job model.

 New migration: apps/dispatcher/alembic/versions/004_add_revision_count_to_jobs.py
 ALTER TABLE job ADD COLUMN revision_count INTEGER NOT NULL DEFAULT 0;

 Dispatcher changes — apps/dispatcher/app/dispatcher.py

 In the post-completion handler (after a reviewer job is marked complete):
 async def _handle_reviewer_completion(job, output, session):
     if output.get("verdict") == "request_changes" and job.revision_count < 1:
         # Find the original developer job this reviewer depends on
         developer_role = "backend_developer" if job.role == "reviewer_backend" else "frontend_developer"
         # Create revision developer job
         revision_dev_job = Job(
             run_id=job.run_id,
             role=developer_role,
             status="pending",
             revision_count=1,
             depends_on=[job.index],  # depends on the reviewer
             ...
         )
         session.add(revision_dev_job)
         # Create second-pass reviewer job depending on revision developer
         revision_reviewer_job = Job(
             run_id=job.run_id,
             role=job.role,
             status="pending",
             revision_count=1,  # marks as final pass
             depends_on=[revision_dev_job.index],
             ...
         )
         session.add(revision_reviewer_job)

 Input context for revision developer job

 The revision developer receives in {{dependencies_output}}:
 - job_0: original developer's code_output (from the job the reviewer reviewed)
 - job_1: reviewer's review_result (findings, severity, fixes)

 The developer agent prompts already handle this via {{dependencies_output}} — add a note to backend-developer.md and
 frontend-developer.md:
 If dependencies_output contains a review_result with verdict "request_changes",
 this is a revision task. Apply the findings as surgical fixes to the existing code.
 Do not rewrite from scratch.

 ---
 Files Summary

 New files

 ┌────────────────────────────────────────────────────────────────────┬───────────────────────────────────┐
 │                                File                                │              Purpose              │
 ├────────────────────────────────────────────────────────────────────┼───────────────────────────────────┤
 │ Plans/AGENT_REVIEW.md                                              │ Full brainstorm analysis document │
 ├────────────────────────────────────────────────────────────────────┼───────────────────────────────────┤
 │ packages/agents/unit-tester.md                                     │ Unit tester agent                 │
 ├────────────────────────────────────────────────────────────────────┼───────────────────────────────────┤
 │ packages/agents/integration-tester.md                              │ Integration tester agent          │
 ├────────────────────────────────────────────────────────────────────┼───────────────────────────────────┤
 │ packages/agents/context-summarizer.md                              │ Context compression agent         │
 ├────────────────────────────────────────────────────────────────────┼───────────────────────────────────┤
 │ packages/agents/documentation-writer.md                            │ Final docs generator agent        │
 ├────────────────────────────────────────────────────────────────────┼───────────────────────────────────┤
 │ apps/dispatcher/alembic/versions/004_add_revision_count_to_jobs.py │ DB migration                      │
 └────────────────────────────────────────────────────────────────────┴───────────────────────────────────┘

 Modified files

 ┌───────────────────────────────────────┬─────────────────────────────────────────────────────────────┐
 │                 File                  │                           Change                            │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ packages/agents/planner.md            │ New role list, new DAG rules for split testers + new agents │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ packages/agents/reviewer-backend.md   │ Context contract, example                                   │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ packages/agents/reviewer-frontend.md  │ Model fix (→ gpt-4o), context contract, example             │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ packages/agents/backend-developer.md  │ Context contract, example, revision task note               │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ packages/agents/frontend-developer.md │ Context contract, example, revision task note               │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ packages/agents/solution-designer.md  │ Context contract, example                                   │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ packages/agents/database-architect.md │ Context contract, example                                   │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ packages/agents/devops.md             │ Quantitative risk thresholds                                │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ packages/agents/debugger.md           │ Context contract                                            │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ packages/agents/tester.md             │ Rename to deprecated                                        │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ apps/dispatcher/app/models.py         │ Add revision_count field to Job                             │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ apps/dispatcher/app/dispatcher.py     │ Feedback loop logic + context summarizer threshold check    │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ apps/dispatcher/app/config.py         │ Add CONTEXT_SUMMARIZER_THRESHOLD_KB setting                 │
 ├───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
 │ apps/dispatcher/app/agent_routing.py  │ Add new roles to ROUTING_TABLE                              │
 └───────────────────────────────────────┴─────────────────────────────────────────────────────────────┘

 ---
 Implementation Order

 1. Plans/AGENT_REVIEW.md (document, no code risk)
 2. New agent MD files (unit-tester, integration-tester, context-summarizer, documentation-writer)
 3. Planner prompt update (role list, DAG rules)
 4. Prompt improvements (context contracts, examples, model fix, thresholds)
 5. models.py + migration (add revision_count)
 6. config.py (add threshold setting)
 7. agent_routing.py (add new roles)
 8. dispatcher.py (context summarizer injection + feedback loop)

 ---
 Verification

 1. Run npm run build in apps/frontend (no TypeScript errors — agent data file may reference new roles)
 2. Run alembic upgrade head — migration applies cleanly
 3. Start Docker stack (docker compose up), submit a test task in manual mode:
   - Verify unit_tester and integration_tester jobs appear separately in RunView
   - Verify documentation_writer job appears as final node
 4. Simulate a large context by submitting a task that produces large Solution Designer output — verify context_summarizer job is
 auto-inserted
 5. Submit a task where the reviewer will likely return request_changes — verify revision developer + second reviewer jobs appear in
  the run
 6. Run existing backend tests: cd apps/dispatcher && python -m pytest — verify no regressions