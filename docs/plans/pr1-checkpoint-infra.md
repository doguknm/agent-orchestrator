# PR1 — Human-in-the-loop Checkpoints: Infrastructure

> **Status:** Ready to execute  
> **Scope:** Plumbing only — no checkpoint conditions fire in production yet  
> **Depends on:** nothing (first PR in the series)  
> **Followed by:** PR2 (reviewer 2nd-pass gate), PR3 (tester/parse/provider/watchdog gates)

---

## Why this PR exists

The pipeline currently has no way to pause and ask the user what to do when something goes wrong mid-run. There are five high-value situations where a human decision is better than silent failure:

1. Reviewer 2nd-pass still has blockers (ships broken code silently today)
2. Tester failed with no debugger in the DAG (swallowed silently today)
3. Critical node JSON parse error (stored as raw, poisons all downstream)
4. Provider fallback chain exhausted (job literally cannot proceed)
5. Job timeout / hang (token_inspector hang is the motivating example)

PR1 builds the complete plumbing — new DB columns, backend helpers, API endpoints, SSE event, and full UI component — without wiring any of the five trigger conditions. Verification is done via a dev-only trigger endpoint. PRs 2 and 3 wire the actual trigger points.

---

## Background: sidebar change impact

A `RunSidebar` component was recently added to the global layout (`layout.tsx`). It renders a 220px-wide sticky list of all runs with status dots. This affects PR1 in three ways:

1. **`awaiting_checkpoint` status dot** — `RunSidebar.tsx` currently shows amber pulse for `awaiting_human_input` and `awaiting_approval`. The new `awaiting_checkpoint` status must be added to that condition so the sidebar correctly signals "waiting for user".
2. **`GET /runs` list endpoint is missing** — `RunSidebar.tsx` calls `getRuns()` → `GET /runs`, but `runs.py` only has `POST /runs` + `GET /runs/{run_id}`. The sidebar run list is silently broken (`.catch(() => {})` eats the error). Added to PR1 scope since navigating between runs during a checkpoint session requires a working sidebar.
3. **Layout width is already accounted for** — `RunView` constrains to `max-w-2xl mx-auto p-6`. `CheckpointCard` lives in the same container. No layout changes needed.

---

## New concepts

### Run status added
| Status | Meaning |
|---|---|
| `awaiting_checkpoint` | Run is paused; a job hit a checkpoint condition and is waiting for user action |

### Job statuses added
| Status | Meaning |
|---|---|
| `superseded` | Job was retried; this row is the old version. A newer row (`superseded_by`) replaced it |
| `cancelled` | Reserved for future use (e.g. abort cascade). Defined in type system now, not yet wired |

### New Job columns (migration 007)
| Column | Type | Meaning |
|---|---|---|
| `checkpoint_reason` | `TEXT NULL` | Why this job is paused: `reviewer_blockers`, `tester_failed`, `parse_error`, `provider_exhausted`, `job_timeout` |
| `superseded_by` | `UUID NULL → jobs.id` | FK to the new Job row created when the user retried this one |
| `retry_of` | `UUID NULL → jobs.id` | FK back to the original Job row (inverse of `superseded_by`) |

### New SSE event
```
checkpoint_required:
  run_id: string
  job_id: string
  job_index: number
  role: string
  checkpoint_type: CheckpointType
  context_summary: string           ← 1–3 sentence plain-English blurb
  offending_output: unknown | null  ← the job output that triggered the pause
  available_actions: CheckpointAction[]
  downstream_job_indexes: number[]  ← for the "may affect N dependents" warning
```

### Checkpoint action matrix
| `checkpoint_type` | Available actions |
|---|---|
| `reviewer_blockers` | `retry`, `approve`, `abort` |
| `tester_failed` | `retry`, `approve`, `abort` |
| `parse_error` | `retry`, `abort` |
| `provider_exhausted` | `retry_with_model`, `abort` |
| `job_timeout` | `retry`, `abort` |

### New API endpoints
| Method | Path | Body | Action |
|---|---|---|---|
| `POST` | `/runs/{run_id}/checkpoint/{job_index}/approve` | — | Mark resolved, resume downstream |
| `POST` | `/runs/{run_id}/checkpoint/{job_index}/retry` | `{ model?: string }` | Supersede old job, create new one, resume |
| `POST` | `/runs/{run_id}/checkpoint/{job_index}/abort` | — | Mark run failed |
| `GET` | `/runs` | — | List all runs (fixes silent sidebar bug) |

### New log tags
| Tag | Fires when |
|---|---|
| `[CHECKPOINT]` | Checkpoint raised or resolved |
| `[RETRY     ]` | User-initiated job retry |
| `[SUPERSEDE ]` | Old job marked superseded |

---

## Retry semantics

Per design decision: **retry does NOT cascade**. The retried job re-runs; downstream jobs that already completed keep their outputs. The UI shows a warning banner listing affected dependents so the user can make an informed choice.

- Old job row: `status = "superseded"`, `superseded_by = <new_job_id>`
- New job row: same `role`, `description`, `depends_on`, `complexity`, `estimated_tokens`; `input_context = None` (refilled by `_inject_input_contexts`); `retry_of = <old_job_id>`; `model = model_override or old_job.model`
- `run.status` returns to `"running"` immediately on retry
- `_inject_input_contexts` + `_promote_ready_jobs` called after retry job creation so it enters the scheduler on the next tick

---

## Files changed

### Backend

| File | Action | Notes |
|---|---|---|
| `apps/dispatcher/alembic/versions/007_add_checkpoint_fields.py` | **Create** | 3 nullable columns on `jobs` |
| `apps/dispatcher/app/models.py` | **Edit** | Add 3 fields to `Job` SQLModel |
| `apps/dispatcher/app/checkpoints.py` | **Create** | `raise_checkpoint`, `resolve_checkpoint_approve`, `resolve_checkpoint_retry`, `resolve_checkpoint_abort` |
| `apps/dispatcher/app/routes/checkpoints.py` | **Create** | 3 checkpoint endpoints |
| `apps/dispatcher/app/routes/runs.py` | **Edit** | Add `GET /runs` list endpoint |
| `apps/dispatcher/app/main.py` | **Edit** | Register checkpoint router |
| `apps/dispatcher/app/dispatcher.py` | **Edit** | `_maybe_complete_run`: treat `superseded` as terminal (exclude from "did everything finish?" check) |
| `apps/dispatcher/app/config.py` | **Edit** | Add `max_job_duration_seconds: int = 300` (used by PR3 watchdog; defined now to avoid a second config change) |

### Frontend

| File | Action | Notes |
|---|---|---|
| `apps/frontend/src/lib/types.ts` | **Edit** | Add `awaiting_checkpoint` to `RunStatus`; `superseded`/`cancelled` to `JobStatus`; `checkpoint_required` to `SSEEventType`; `CheckpointType`, `CheckpointAction`, `CheckpointRequiredPayload` interfaces; `checkpoint_reason`, `superseded_by`, `retry_of` to `Job` |
| `apps/frontend/src/lib/api.ts` | **Edit** | Add `approveCheckpoint`, `retryCheckpoint`, `abortCheckpoint` |
| `apps/frontend/src/components/SSEStream.tsx` | **Edit** | Add `checkpoint_required` to `SSE_EVENTS` array |
| `apps/frontend/src/components/CheckpointCard.tsx` | **Create** | Full checkpoint UI component |
| `apps/frontend/src/components/RunView.tsx` | **Edit** | Capture `checkpoint_required` SSE; render `CheckpointCard` when `run.status === "awaiting_checkpoint"` |
| `apps/frontend/src/components/JobCard.tsx` | **Edit** | Add `superseded` to `STATUS_COLOR`; render superseded visual state |
| `apps/frontend/src/components/RunSidebar.tsx` | **Edit** | Add `awaiting_checkpoint` to amber-pulse StatusDot condition |

### Docs

| File | Action |
|---|---|
| `AGENTS.md` | Add `awaiting_checkpoint` to Run statuses; `superseded`/`cancelled` to Job statuses; `checkpoint_required` to SSE events table; `[CHECKPOINT]`/`[RETRY]`/`[SUPERSEDE]` to log tags; `GET /runs` to routes table; new gotcha for superseded jobs in `_maybe_complete_run` |
| `README.md` | Add `GET /runs` to API overview table; add checkpoint log tags |

---

## `checkpoints.py` function specs

### `raise_checkpoint(job, checkpoint_type, context_summary, offending_output, available_actions, downstream_job_indexes, session)`
- Sets `run.status = "awaiting_checkpoint"`
- Sets `job.checkpoint_reason = checkpoint_type`
- Commits
- Emits `checkpoint_required` SSE event
- Logs `[CHECKPOINT] run=... job=... type=...`
- **Entirely wrapped in `try/except`** — on error logs a warning and returns without raising. Same non-blocking contract as `_handle_inspector_completion`.

### `resolve_checkpoint_approve(run_id, job_index, session)`
- Finds job by `(run_id, index)`
- Validates `run.status == "awaiting_checkpoint"` (409 otherwise)
- Clears `job.checkpoint_reason = None`
- Sets `run.status = "running"`
- Calls `_inject_input_contexts` + `_promote_ready_jobs` + `_maybe_complete_run`
- Logs `[CHECKPOINT] approved`

### `resolve_checkpoint_retry(run_id, job_index, model_override, session)`
- Finds job by `(run_id, index)`
- Validates `run.status == "awaiting_checkpoint"` (409 otherwise)
- Creates new Job row (same role/description/depends_on/complexity/estimated_tokens, `input_context=None`, `retry_of=old_job.id`, `model=model_override or old_job.model`, `status="pending"` if has deps else `"ready"`)
- Sets old job `status="superseded"`, `superseded_by=new_job.id`
- Sets `run.status = "running"`
- Calls `_inject_input_contexts` + `_promote_ready_jobs`
- Logs `[RETRY]` + `[SUPERSEDE]`

### `resolve_checkpoint_abort(run_id, job_index, session)`
- Sets `run.status = "failed"`, `run.completed_at = _now()`
- Emits `run_failed` SSE
- Logs `[CHECKPOINT] aborted`

---

## `CheckpointCard.tsx` UI spec

```
┌─────────────────────────────────────────────────────┐
│ [amber badge] CHECKPOINT  ·  <role>                  │
│ <context_summary>                                    │
│                                                      │
│ ▶ Offending output  (collapsed <details>)            │
│                                                      │
│ ⚠ This job has N dependents: <role>, <role>, ...     │  ← only if downstream_job_indexes.length > 0
│   Retrying may make their outputs inconsistent.      │
│                                                      │
│  [model dropdown]                                    │  ← only for retry_with_model action
│  [Retry]  [Approve & continue]  [Abort run]          │
└─────────────────────────────────────────────────────┘
```

Button variants:
- **Retry** / **Retry with model** — `variant="default"` (primary)
- **Approve & continue** — `variant="outline"` (secondary escape hatch)
- **Abort run** — `variant="destructive"`

All buttons disabled + show loading spinner while any API call is in-flight.  
Model dropdown for `retry_with_model`: reuse `MODEL_GROUPS` + `useProviders()` from `PlannerReview`. Only configured providers enabled.

---

## `_maybe_complete_run` change

```python
# Before
real_jobs = [j for j in all_jobs if j.role not in ("planner", "project_manager", "token_inspector")]
if all(j.status in ("completed", "failed") for j in real_jobs):
    ...

# After
EXCLUDED_ROLES = {"planner", "project_manager", "token_inspector"}
real_jobs = [j for j in all_jobs if j.role not in EXCLUDED_ROLES]
# superseded jobs are treated as terminal (they will never complete/fail further)
if all(j.status in ("completed", "failed", "superseded") for j in real_jobs):
    # Only count non-superseded jobs for the pass/fail verdict
    non_superseded = [j for j in real_jobs if j.status != "superseded"]
    run.status = "completed" if all(j.status == "completed" for j in non_superseded) else "failed"
```

---

## Verification steps (manual, after `make migrate`)

1. Start a run in manual mode → completes normally. No regression.
2. Start a run in auto_route mode → planner + inspector → approval screen → approve → completes normally. No regression.
3. Hit `POST /runs` list → sidebar populates with runs. `awaiting_checkpoint` shows amber pulse.
4. During any active run: `POST /runs/{id}/checkpoint/0/approve` (raw curl) → `409 Conflict` (job 0 is not at a checkpoint). Endpoint is reachable.
5. With a seeded `awaiting_checkpoint` run (manually update DB): `GET /runs/{id}` returns `status: "awaiting_checkpoint"`. `RunView` renders `CheckpointCard`. All three action buttons visible.
6. Click Retry → old job becomes `superseded` in DB and UI (grey, strikethrough). New job row appears, enters scheduler.
7. Click Approve → run resumes, downstream jobs promoted to ready.
8. Click Abort → run status becomes `failed`. SSE `run_failed` fires. Sidebar dot turns red.
9. `retry_with_model`: seed a `provider_exhausted` checkpoint payload (only `available_actions: ["retry_with_model", "abort"]`). Approve button absent. Model dropdown appears before Retry. Selecting a model and retrying creates new job with correct model override.
10. Superseded job in `JobCard` renders grey with "superseded" badge and no action buttons.

---

## Open items (deferred to PR2/PR3)

- Actual checkpoint trigger conditions (none fire in PR1 production builds)
- `revision_count` semantics when reviewer retry pushes past 1 (PR2 decision)
- Tester `verdict` field: add to prompts or derive from schema (PR3 decision)
- `cancelled` status wiring (reserved in type system, not yet used)
- Dev-only `_dev_trigger_checkpoint` endpoint — may add as a convenience during PR2 testing
