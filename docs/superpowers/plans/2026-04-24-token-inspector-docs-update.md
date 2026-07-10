# Token Inspector — Documentation Update Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring AGENTS.md and all frontend Documentation pages into sync with the completed Token Inspector implementation.

**Architecture:** The Token Inspector feature added a new `token_usage` DB table, a new `token_inspector` agent, 3 new API routes, 2 new frontend settings components, and a `job_token_warning` SSE event. None of these are yet reflected in AGENTS.md or the frontend docs tabs. This plan updates those reference docs only — no code changes.

**Tech Stack:** Markdown editing, TypeScript (TSX) editing. No new files created except where noted.

---

## File Map

| File | Change |
|---|---|
| `AGENTS.md` | Add TokenUsage model, actual_tokens on Job, 2 alembic migrations, token_inspector route, agent, log tags, SSE event, frontend components |
| `apps/frontend/src/components/docs/data/agents.ts` | Add `token_inspector` entry to `AGENT_DEFS` |
| `apps/frontend/src/components/docs/data/pipeline-views.ts` | Add `token_inspector` node to auto_route view (between planner and await_approval); add advisory node to manual view |
| `apps/frontend/src/components/docs/changelog/ChangelogTab.tsx` | Add 2026-04-24 "Token Inspector" changelog entry |

---

### Task 1: Update AGENTS.md — Monorepo layout section

**Files:**
- Modify: `AGENTS.md` (monorepo layout block)

- [ ] **Step 1: Update `apps/dispatcher/` layout block**

In the `apps/dispatcher/app/` section, add the following entries in the correct position (after `routes/context.py`):

```
      routes/
        runs.py           POST /runs (creates Run + planner job), GET /runs/{id}
        jobs.py           GET /runs/{id}/jobs
        sse.py            GET /runs/{id}/stream  (EventSource endpoint)
        context.py        POST /context/upload, POST /context/github  (RAG ingestion)
        providers.py      GET /providers  (list all models with output_limit per provider)
        settings.py       GET/PUT /settings  (app-level key-value settings)
        token_inspector.py  GET /token-inspector/history, GET /token-inspector/limits,
                            POST /token-inspector/limits
```

- [ ] **Step 2: Update the alembic/versions block**

The versions block currently ends at `004_add_revision_count_to_jobs.py`. Add:

```
      versions/
        001_initial_schema.py       Creates runs, jobs, sse_events, context_sources tables.
        002_add_routing_fields.py   Adds routing_mode, preferred_provider, agent_models to runs.
        003_add_settings_table.py   Adds app_settings table.
        004_add_revision_count_to_jobs.py  Adds revision_count INTEGER DEFAULT 0 to jobs.
        005_add_token_usage_table.py       Creates token_usage table + two indexes.
        006_add_actual_tokens_to_jobs.py   Adds actual_tokens INTEGER nullable to jobs.
```

- [ ] **Step 3: Update models.py description**

Change:

```
    models.py           SQLModel tables: Run, Job, SSEEvent, ContextSource.
```

To:

```
    models.py           SQLModel tables: Run, Job, SSEEvent, ContextSource, TokenUsage.
```

- [ ] **Step 4: Update `packages/agents/` block**

After `context-summarizer.md` and `documentation-writer.md`, add:

```
  token-inspector.md   Auto-injected after the planner. Analyses historical token usage
                       per role/model/complexity, revises estimates using real data or a
                       static baseline, and flags jobs that exceed per-model limits.
                       Never manually added to the DAG.
```

- [ ] **Step 5: Update `apps/frontend/` layout block**

In the `src/components/` section add:

```
    settings/
      TokenLimits.tsx     Per-model max token configuration. One editable row per model;
                          saves custom overrides to /token-inspector/limits.
      TokenHistory.tsx    Historical token usage table. Columns: Role | Model | Complexity |
                          Avg Actual | Planner Avg | Data Points | Accuracy %. Confidence
                          badge per row.
```

And add the settings page:

```
  src/app/
    page.tsx             Home — TaskForm.
    runs/[id]/page.tsx   Run detail — RunView.
    settings/page.tsx    Settings — tabs: General | Token Inspector.
```

- [ ] **Step 6: Commit**

```bash
git add AGENTS.md
git commit -m "docs: update AGENTS.md monorepo layout for token inspector"
```

---

### Task 2: Update AGENTS.md — Data model section

**Files:**
- Modify: `AGENTS.md` (Data model section)

- [ ] **Step 1: Update the Run/Job/SSEEvent diagram**

Change the diagram from:

```
Run (1) ──── (N) Job
 |                |
 └── (N) SSEEvent └── (N) SSEEvent
 |
 └── (N) ContextSource
```

To:

```
Run (1) ──── (N) Job
 |                |
 └── (N) SSEEvent └── (N) SSEEvent
 |                |
 └── (N) ContextSource └── (N) TokenUsage
```

- [ ] **Step 2: Update the Job field description**

Find the **Job** paragraph and add `actual_tokens` to the field list. The current sentence ends with `revision_count (INTEGER, default 0...)`. Change it to:

```
**Job** — one agent execution within a run. Fields: `id`, `run_id`, `index` (position in DAG), `role` (maps to agent .md filename), `model` (LLM string e.g. `openai/gpt-4o`), `description`, `depends_on` (list of job indexes that must complete first), `status` (pending → ready → running → completed/failed), `input_context` (JSONB — outputs of dependency jobs, keyed `job_{index}`), `output` (JSONB — parsed JSON from LLM response), `complexity` (1–5), `estimated_tokens`, `actual_tokens` (INTEGER nullable — actual output token count from the provider API, written after job completion), `revision_count` (INTEGER, default 0 — guards the reviewer→developer feedback loop; max 1 revision pass per reviewer).
```

- [ ] **Step 3: Add TokenUsage paragraph after the Job paragraph**

After the **Job** paragraph, add:

```
**TokenUsage** — one row written per completed job. Fields: `id`, `job_id` (FK to jobs), `run_id` (FK to runs), `role`, `model`, `complexity` (1–5), `estimated_tokens` (planner's estimate), `actual_tokens` (real count from provider API), `recorded_at`. Indexed on `(run_id)` and `(role, model, complexity)` for the token inspector's GROUP BY queries.
```

- [ ] **Step 4: Commit**

```bash
git add AGENTS.md
git commit -m "docs: update AGENTS.md data model for TokenUsage + actual_tokens"
```

---

### Task 3: Update AGENTS.md — Run execution flow, Logging, and SSE sections

**Files:**
- Modify: `AGENTS.md` (steps 3, Logging table, SSE event types table)

- [ ] **Step 1: Update step 4 of the run execution flow**

The current step 4 reads:
> 4. The planner returns a `subtask_list` JSON...

After step 4 (`_spawn_subtasks()`) and before step 6 (`_inject_input_contexts()`), add a new step 5a:

Find the numbered list and after step 5, add:

```
5a. (auto_route mode only) `_inject_token_inspector()` is called (wrapped in `try/except`). A `token_inspector` job is inserted at the next index with `depends_on=[planner_index]`, status=`ready`. The run is NOT set to `awaiting_approval` yet — the token inspector runs first. If `_inject_token_inspector()` fails for any reason, the pipeline continues without it.
```

- [ ] **Step 2: Update step 11 (awaiting_approval)**

Find the sentence about `run.status = "awaiting_approval"` in the execution flow and clarify:

Current step (step with `_maybe_complete_run`):
> For `reviewer_backend` and `reviewer_frontend` jobs...

After step 10, update step 11 to:

```
11. (auto_route mode) When the `token_inspector` job completes (or fails), the dispatcher sets `run.status = "awaiting_approval"` and emits a `planner_review` SSE event. If the token inspector succeeded, the event includes the `token_budget_report`; if it failed, the raw planner output is used and no budget report is included. The pipeline does not block on the inspector's verdict.
```

- [ ] **Step 3: Add token inspector log tags to the Logging table**

Find the logging table and add the following rows after `[REVISION  ]`:

```
| `[TOKEN_REC ]` | `INFO` | Successful token usage record written to DB after job completion |
| `[TOKEN_WARN]` | `WARNING` | Job estimated tokens exceeds configured per-model max (non-blocking) |
| `[TOKEN_INJ ]` | `INFO` | token_inspector job successfully injected into the DAG |
| `[TOKEN_ERR ]` | `WARNING` | Any token inspector operation failed and was skipped; pipeline continues |
```

- [ ] **Step 4: Add `job_token_warning` to SSE event types table**

Find the SSE event types table and add:

```
| `job_token_warning` | `{job_id, role, model, estimated_tokens, max_tokens}` | Estimated tokens exceeds configured per-model max; job still runs |
```

- [ ] **Step 5: Commit**

```bash
git add AGENTS.md
git commit -m "docs: update AGENTS.md run flow, logging, and SSE events for token inspector"
```

---

### Task 4: Update AGENTS.md — Key architectural decisions + Known gotchas

**Files:**
- Modify: `AGENTS.md`

- [ ] **Step 1: Add token inspector architectural decision**

After the "Why are packages/rag and packages/prompts separate from apps/dispatcher?" section, add:

```
### Why is the token inspector non-blocking by design?
Every token inspector operation (recording, injection, querying, warning) is wrapped in `try/except`. On any error it logs at WARNING or ERROR level and continues. The feature is advisory — it must never prevent a job from starting, a job from completing, or a run from finishing. This was a deliberate design constraint: the token cost of instrumentation is zero if it fails.
```

- [ ] **Step 2: Add token inspector known gotcha**

After gotcha 10 ("agentModels UI selections are not yet wired to the backend"), add:

```
11. **token_inspector runs before awaiting_approval in auto_route mode** — the run does not pause for user approval until the token inspector job completes. If the inspector job fails (LLM error or injection failure), the `planner_review` SSE event is still emitted but without the `token_budget_report` field. The frontend must handle both cases.

12. **AppSetting key format for model limits** — `max_tokens_{model_sanitized}` where `model_sanitized` replaces `/` and `:` with `_`. For example, `openai/gpt-4o` → `max_tokens_openai_gpt-4o`. This is the key used by both the backend route and the dispatcher warning guard.
```

- [ ] **Step 3: Commit**

```bash
git add AGENTS.md
git commit -m "docs: add token inspector arch decision and gotchas to AGENTS.md"
```

---

### Task 5: Add `token_inspector` to frontend agent reference data

**Files:**
- Modify: `apps/frontend/src/components/docs/data/agents.ts`

- [ ] **Step 1: Add token_inspector entry**

After the `context_summarizer` entry (the last `system` type), add before the closing `]` of `AGENT_DEFS`:

```typescript
  {
    role: "token_inspector",
    label: "Token Inspector",
    type: "system",
    defaultModel: "gemini/gemini-2.0-flash",
    purpose: "Auto-injected after the planner in auto_route mode (advisory in manual mode). Analyses historical token usage per role/model/complexity, revises the planner's estimates using real data or a static baseline, and flags jobs that exceed per-model limits. Never manually added to the DAG.",
    input: "subtask_list from planner, historical_averages (GROUP BY from token_usage table), model_limits (AppSetting overrides merged with ModelInfo defaults)",
    output: "token_budget_report — total_estimated_tokens, confidence (high/medium/low), per_job array with inspector_estimate and source (historical/baseline), warnings list",
    dependsOn: ["planner"],
    dependedOnBy: [],
    addedDate: "2026-04-24",
  },
```

- [ ] **Step 2: Verify the file compiles (TypeScript check)**

```bash
cd apps/frontend && npx tsc --noEmit 2>&1 | head -20
```

Expected: no errors related to `agents.ts`.

- [ ] **Step 3: Commit**

```bash
git add apps/frontend/src/components/docs/data/agents.ts
git commit -m "docs: add token_inspector agent to frontend agent reference"
```

---

### Task 6: Update pipeline-views.ts — auto_route and manual views

**Files:**
- Modify: `apps/frontend/src/components/docs/data/pipeline-views.ts`

- [ ] **Step 1: Update auto_route nodes**

In `autoRouteNodes`, the current flow is `planner → await_approval → user_approves`. The token inspector now runs between planner and await_approval. Update the array to shift existing rows down by 1 and insert token_inspector at row 2:

Replace the `autoRouteNodes` array with:

```typescript
const autoRouteNodes: Node<PipelineNodeData>[] = [
  n("user",               2, 0,  { label: "User",                sublabel: "Submits task",              nodeStyle: "user" }),
  n("planner",            2, 1,  { label: "Planner",             sublabel: "openai/gpt-4o",             agentType: "orchestrator" }),
  n("token_inspector",    2, 2,  { label: "Token Inspector",     sublabel: "gemini/gemini-2.0-flash",   agentType: "system" }),
  n("await_approval",     2, 3,  { label: "Awaiting Approval",   sublabel: "run paused",                nodeStyle: "pause" }),
  n("user_approves",      2, 4,  { label: "User Approves",       sublabel: "reviews plan + budget",     nodeStyle: "user" }),
  n("solution_designer",  2, 5,  { label: "Solution Designer",   sublabel: "openai/gpt-4o",             agentType: "support" }),
  n("db_architect",       1, 6,  { label: "DB Architect",        sublabel: "gemini/gemini-2.5-pro",     agentType: "developer" }),
  n("fe_dev",             3, 6,  { label: "Frontend Dev",        sublabel: "gemini/gemini-2.5-pro",     agentType: "developer" }),
  n("be_dev",             1, 7,  { label: "Backend Dev",         sublabel: "gemini/gemini-2.5-pro",     agentType: "developer" }),
  n("unit_tester",        1, 8,  { label: "Unit Tester",         sublabel: "gemini/gemini-2.0-flash",   agentType: "support" }),
  n("int_tester",         3, 8,  { label: "Integration Tester",  sublabel: "gemini/gemini-2.5-pro",     agentType: "support" }),
  n("debugger",           2, 9,  { label: "Debugger",            sublabel: "if tests fail",             agentType: "support" }),
  n("reviewer_be",        1, 10, { label: "Backend Reviewer",    sublabel: "openai/gpt-4o",             agentType: "reviewer" }),
  n("reviewer_fe",        3, 10, { label: "Frontend Reviewer",   sublabel: "openai/gpt-4o",             agentType: "reviewer" }),
  n("devops",             2, 11, { label: "DevOps",              sublabel: "openai/gpt-4o-mini",        agentType: "developer" }),
  n("doc_writer",         2, 12, { label: "Docs Writer",         sublabel: "optional final node",       agentType: "support" }),
  n("completion",         2, 13, { label: "Completed",           nodeStyle: "completion" }),
]
```

- [ ] **Step 2: Update auto_route edges**

Replace `autoRouteEdges` with (adding token_inspector edges, removing old `pl-aa` edge, adding new chain):

```typescript
const autoRouteEdges: Edge[] = [
  e("u-pl",    "user",             "planner"),
  e("pl-ti",   "planner",          "token_inspector", "suggests models"),
  e("ti-aa",   "token_inspector",  "await_approval",  "budget report"),
  e("aa-ua",   "await_approval",   "user_approves"),
  e("ua-sd",   "user_approves",    "solution_designer","confirmed"),
  e("sd-db",   "solution_designer","db_architect"),
  e("sd-fe",   "solution_designer","fe_dev"),
  e("db-be",   "db_architect",     "be_dev"),
  e("be-ut",   "be_dev",           "unit_tester"),
  e("be-it",   "be_dev",           "int_tester"),
  e("fe-ut",   "fe_dev",           "unit_tester"),
  e("fe-it",   "fe_dev",           "int_tester"),
  dash("ut-dbg","unit_tester",     "debugger",        "if fail"),
  dash("it-dbg","int_tester",      "debugger",        "if fail"),
  e("be-rb",   "be_dev",           "reviewer_be"),
  e("fe-rf",   "fe_dev",           "reviewer_fe"),
  dash("rb-rev","reviewer_be",     "be_dev",          "↩ revision pass"),
  dash("rf-rev","reviewer_fe",     "fe_dev",          "↩ revision pass"),
  e("be-dv",   "be_dev",           "devops"),
  e("fe-dv",   "fe_dev",           "devops"),
  e("dv-dw",   "devops",           "doc_writer"),
  e("dw-c",    "doc_writer",       "completion"),
  e("rb-c",    "reviewer_be",      "completion"),
  e("rf-c",    "reviewer_fe",      "completion"),
  e("dbg-c",   "debugger",         "completion"),
]
```

- [ ] **Step 3: Update manual view — add token_inspector as advisory parallel node**

In `manualNodes`, add the token inspector as an advisory node running in parallel with the downstream jobs (col=4, row=2, alongside solution_designer). Shift layout only if needed — place it at a new column 4 at row 1 to show it runs in parallel immediately after planner:

Add to `manualNodes` (after planner node):

```typescript
  n("token_inspector",    4, 1,  { label: "Token Inspector",     sublabel: "advisory",                agentType: "system" }),
```

Add to `manualEdges`:

```typescript
  dash("pl-ti",  "planner",         "token_inspector", "advisory"),
```

- [ ] **Step 4: Verify the file compiles**

```bash
cd apps/frontend && npx tsc --noEmit 2>&1 | head -20
```

Expected: no errors related to `pipeline-views.ts`.

- [ ] **Step 5: Commit**

```bash
git add apps/frontend/src/components/docs/data/pipeline-views.ts
git commit -m "docs: add token_inspector to pipeline views (auto_route + manual advisory)"
```

---

### Task 7: Add Token Inspector changelog entry to frontend docs

**Files:**
- Modify: `apps/frontend/src/components/docs/changelog/ChangelogTab.tsx`

- [ ] **Step 1: Add new changelog entry**

In `ChangelogTab.tsx`, prepend a new entry to the `CHANGELOG` array (before the existing `2026-04-23` entry):

```typescript
  {
    date: "2026-04-24",
    title: "Token Inspector",
    items: [
      {
        tag: "new",
        text: "token_inspector agent (gemini/gemini-2.0-flash) — auto-injected after the planner in auto_route mode. Analyses historical token usage per role/model/complexity from the token_usage table, revises planner estimates using real data or a static baseline, and flags jobs that exceed per-model limits.",
      },
      {
        tag: "new",
        text: "token_usage DB table (migration 005) — records actual token counts per completed job, keyed by role, model, and complexity. Indexed for GROUP BY aggregation.",
      },
      {
        tag: "new",
        text: "actual_tokens field on Job (migration 006) — written after each job completes. Nullable INTEGER, default null.",
      },
      {
        tag: "new",
        text: "Token Inspector settings tab — per-model max token limits (editable, saved to AppSetting) and historical usage table (read-only, sourced from /token-inspector/history).",
      },
      {
        tag: "new",
        text: "job_token_warning SSE event — emitted before a job starts when its estimated_tokens exceeds the configured per-model max. Non-blocking; job runs regardless. Displayed as a yellow warning banner on the JobCard.",
      },
      {
        tag: "new",
        text: "3 new API routes: GET /token-inspector/history (aggregated usage by role/model/complexity), GET /token-inspector/limits (effective limits merging user overrides and model defaults), POST /token-inspector/limits (upsert or delete a custom override).",
      },
      {
        tag: "changed",
        text: "auto_route mode: token_inspector now runs between planner completion and awaiting_approval. The planner_review SSE event includes token_budget_report when the inspector succeeds.",
      },
      {
        tag: "changed",
        text: "Provider layer: all 4 providers (Anthropic, OpenAI, Gemini, Ollama) now return actual token counts via on_token callback pattern. Token count extraction is silenced on failure — streaming never blocks.",
      },
    ],
  },
```

- [ ] **Step 2: Verify the file compiles**

```bash
cd apps/frontend && npx tsc --noEmit 2>&1 | head -20
```

Expected: no errors related to `ChangelogTab.tsx`.

- [ ] **Step 3: Commit**

```bash
git add apps/frontend/src/components/docs/changelog/ChangelogTab.tsx
git commit -m "docs: add Token Inspector changelog entry (2026-04-24)"
```

---

### Task 8: Update DocsPage.tsx agent count label

**Files:**
- Modify: `apps/frontend/src/components/docs/DocsPage.tsx`

- [ ] **Step 1: Update the agent count in the tab description**

The current `agents` tab description reads: `"All 14 agents — roles, models, inputs, and outputs"`. With `token_inspector` added it is now 15. Change to:

```typescript
    description: "All 15 agents — roles, models, inputs, and outputs",
```

- [ ] **Step 2: Commit**

```bash
git add apps/frontend/src/components/docs/DocsPage.tsx
git commit -m "docs: update agent count to 15 in DocsPage tab description"
```

---

### Task 9: Final verification — frontend build

**Files:** none (verification only)

- [ ] **Step 1: Run full TypeScript check**

```bash
cd apps/frontend && npx tsc --noEmit 2>&1
```

Expected: exit 0, no errors.

- [ ] **Step 2: Run the dev server and manually open /docs**

```bash
cd apps/frontend && npm run dev
```

Open http://localhost:3000/docs in the browser. Verify:
- Pipeline tab: auto_route view shows `Token Inspector` node between `Planner` and `Awaiting Approval`. Manual view shows it as a dashed advisory branch off `Planner`.
- Agent Reference tab: `token_inspector` entry appears with badge `system`, date `2026-04-24`.
- Changelog tab: `2026-04-24 — Token Inspector` entry appears at the top with all 8 items.

- [ ] **Step 3: Check AGENTS.md**

Read `AGENTS.md` and confirm:
- `TokenUsage` appears in the data model section.
- `actual_tokens` is in the Job field list.
- Log tags `[TOKEN_REC ]`, `[TOKEN_WARN]`, `[TOKEN_INJ ]`, `[TOKEN_ERR ]` are in the logging table.
- `job_token_warning` is in the SSE event types table.
- `token-inspector.md` appears in the agents listing.
- `005_add_token_usage_table.py` and `006_add_actual_tokens_to_jobs.py` appear in alembic/versions.
- `token_inspector.py` route appears in the routes listing.
