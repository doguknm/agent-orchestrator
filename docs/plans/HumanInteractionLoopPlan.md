Final Plan: Human-in-the-loop checkpoints
Ships in three PRs. Each PR is independently runnable and testable.
Shared design (applies to all PRs)
New data
- Run status values: add awaiting_checkpoint (distinct from awaiting_approval, awaiting_human_input).
- Job status values: add superseded (old row after retry), cancelled (future use).
- Job columns (one Alembic migration):
  - checkpoint_reason: str | null — e.g. reviewer_blockers, tester_failed, parse_error, provider_exhausted, job_timeout
  - superseded_by: UUID | null — FK to the new Job row when retried
  - retry_of: UUID | null — FK back to the original on the new row (inverse of superseded_by)
New SSE event
checkpoint_required: {
  run_id: string,
  job_id: string,
  job_index: number,
  role: string,
  checkpoint_type: "reviewer_blockers" | "tester_failed" | "parse_error"
                 | "provider_exhausted" | "job_timeout",
  context_summary: string,        // 1–3 sentence plain-English description
  offending_output: unknown,      // the job output that triggered pause (can be null for timeout)
  available_actions: ("retry" | "retry_with_model" | "approve" | "abort")[],
  downstream_job_indexes: number[],  // for the "this may affect N dependents" warning
}
Action matrix (per checkpoint type)
Type	Retry	Approve meaning
reviewer_blockers	yes	ship with open blockers
tester_failed	yes	skip failing tests, continue
parse_error	yes	— (no approve)
provider_exhausted	yes	— (no approve)
job_timeout	yes	— (no approve)
New endpoints (all under /runs/{id}/)
- POST /checkpoint/{job_index}/approve → mark checkpoint resolved, continue downstream
- POST /checkpoint/{job_index}/retry → body { model?: string }. Creates new Job row with same role/description/depends_on; old row set to superseded, superseded_by = new id. New row: status="ready" or "pending" depending on deps, retry_of set, revision_count copied.
- POST /checkpoint/{job_index}/abort → marks run failed with reason.
Retry mechanics (shared)
Per your decision — retry does not cascade. The retried job re-runs; all downstream work that already completed stays. UI shows a warning banner: "Retrying may make downstream jobs inconsistent with the new output. Affected: <role list>".
Old Job row stays with status='superseded'. UI can render both so the user sees the rejected output.
---
PR 1 — Infrastructure + UI shell (no checkpoints wired yet)
Goal: the plumbing works end-to-end but no actual checkpoint conditions fire. Verifiable via a single dev-only trigger endpoint.
Backend
- Migration: 007_add_checkpoint_fields.py
  - jobs.checkpoint_reason TEXT NULL
  - jobs.superseded_by UUID NULL REFERENCES jobs(id)
  - jobs.retry_of UUID NULL REFERENCES jobs(id)
- apps/dispatcher/app/checkpoints.py (new module):
  - async def raise_checkpoint(job, checkpoint_type, context_summary, offending_output, session) -> None — sets run.status='awaiting_checkpoint', writes job.checkpoint_reason, emits SSE. Wrapped in try/except (same pattern as token inspector — non-blocking).
  - async def resolve_checkpoint_approve(run_id, job_index, session) -> None
  - async def resolve_checkpoint_retry(run_id, job_index, model_override, session) -> None
  - async def resolve_checkpoint_abort(run_id, job_index, session) -> None
  - Pure helpers — no checkpoint trigger logic in this PR.
- app/routes/checkpoints.py (new) — the three endpoints above.
- Dev-only endpoint: POST /runs/{id}/_dev_trigger_checkpoint/{job_index} (gated by settings.debug_mode) → calls raise_checkpoint(...) with a stubbed payload. Used in PR1 manual testing.
- New log tags: [CHECKPOINT], [RETRY     ], [SUPERSEDE].
- _maybe_complete_run: exclude superseded jobs from the "all terminal" check (treat like completed/failed).
Frontend
- types.ts: add CheckpointType, CheckpointRequiredPayload, extend RunStatus with awaiting_checkpoint, extend JobStatus with superseded, extend SSEEventType with checkpoint_required.
- SSEStream.tsx: add checkpoint_required to the subscribed event list.
- api.ts: approveCheckpoint, retryCheckpoint, abortCheckpoint.
- New component CheckpointCard.tsx:
  - Header: role, checkpoint_type badge, context_summary.
  - Collapsible "Offending output" JSON preview.
  - Downstream-effect warning banner (This job has N dependents: <list>. Retrying may make their outputs inconsistent.).
  - Buttons (conditionally rendered per available_actions): Retry, Retry with different model (opens inline model dropdown, reuses MODEL_GROUPS), Approve and continue, Abort run.
- RunView.tsx: capture checkpoint_required events into checkpointsByJobIndex state, render a CheckpointCard above job cards when run.status === "awaiting_checkpoint".
- JobCard.tsx: add a superseded visual state (grey + strikethrough role name + "superseded by job #N" link).
Verification
1. Start a run in manual mode → run completes normally (no regression).
2. Hit _dev_trigger_checkpoint during a run → SSE arrives, RunView renders a CheckpointCard with all four action buttons.
3. Click each action → correct endpoint fires, run resumes/aborts as expected, Job row changes state correctly.
4. Retry → old Job row superseded, new Job row visible, executes again.
---
PR 2 — First real checkpoint: reviewer 2nd-pass blockers
Goal: ship the highest-value gate. Validates the checkpoint pattern works in production conditions.
Backend change
- dispatcher.py:_handle_reviewer_completion:
  - When job.revision_count >= 1 and output.verdict == "request_changes":
    - Build context_summary (e.g. "Second-pass <role> still reports N critical blockers after one revision round.").
    - Call raise_checkpoint(job, "reviewer_blockers", summary, output, session).
    - Available actions: ["retry", "approve", "abort"].
- Retry semantics for reviewer_blockers: resolve_checkpoint_retry spawns a new pair (revision dev + 3rd reviewer) using the same logic as the existing 1st→2nd revision spawn, incrementing revision_count again. The old 2nd-pass reviewer row becomes superseded.
  - Note: no revision-count cap — each retry is user-initiated, so infinite loop risk is user-bounded.
- Approve semantics: resolve_checkpoint_approve simply sets the reviewer's job to completed, promotes downstream.
Verification
1. Run a task that will realistically trigger request_changes twice (feed a known-bad snippet).
2. Confirm run pauses at 2nd-pass, UI shows blockers summary.
3. Click Approve → downstream runs, run completes.
4. Same test, click Retry → 3rd reviewer spawned, old 2nd-pass marked superseded.
5. Same test, click Abort → run ends failed with reason logged.
---
PR 3 — Remaining checkpoints + watchdog
3a. Tester failed with no debugger in DAG
- New handler: _handle_tester_completion(job, output, session, run_id_str) in dispatcher.py.
- Fires when job.role in ("unit_tester", "integration_tester") and tester output indicates failures.
  - Tester output schemas (unit_test_output, integration_test_output) need a canonical "did anything fail?" boolean. Decision needed later: either (a) read from existing fields in the schema, or (b) add a verdict: "pass" | "fail" top-level field to both tester prompts.
- Check if any downstream job in the DAG has role == "debugger" depending on this tester.
  - If yes → no checkpoint (existing debugger handles it).
  - If no → raise tester_failed checkpoint.
- Approve = skip. Retry = re-run tester. Retry model picker: no.
3b. Parse error on critical nodes
- Move the existing [PARSE_ERR] warning into a checkpoint trigger for a whitelisted role set: {"planner", "solution_designer", "database_architect", "backend_developer", "frontend_developer"}.
- Other roles with parse errors still just log [PARSE_ERR] and store {"type": "raw"} (unchanged).
- Approve: not available. Retry + Abort only.
3c. Provider exhausted
- In dispatcher.py except block after the fallback-chain loop exhausts:
  - Raise provider_exhausted checkpoint with offending_output = None, context_summary = f"All providers failed for {role}. Last error: {exc}".
  - Available actions: ["retry_with_model", "abort"].
- resolve_checkpoint_retry with model override → creates new Job row with model = <override>, same role/description/deps, retry_of set.
3d. Job timeout watchdog
- Config: settings.max_job_duration_seconds = 300 (default), plus optional per-role override via AppSetting key max_job_duration_<role>.
- Scheduler additions: at each tick (after the existing dispatch query), run a second query:
    SELECT id, role, started_at FROM jobs
  WHERE status = 'running' AND started_at < NOW() - INTERVAL <threshold>
    For each hit: cancel the asyncio task if tracked (best-effort; may already be hung), mark job failed, raise job_timeout checkpoint.
- Tracking asyncio tasks for cancellation: scheduler.py already does asyncio.create_task(dispatcher_fn(job_id)) but discards the handle. Add a {job_id: Task} dict on app.state and cancel the task on timeout. If the task is mid-LLM-stream it may not cancel cleanly — acceptable; the checkpoint is raised regardless.
Verification (PR3)
1. Force a tester to fail on a DAG without debugger → checkpoint fires.
2. Force a planner parse error (feed a garbage task) → checkpoint fires, retry spawns new planner job.
3. Shut off all provider API keys mid-run → checkpoint fires, retry with different model succeeds.
4. Stub an LLM call with await asyncio.sleep(400) → watchdog fires, checkpoint appears, retry works.
---
Docs
AGENTS.md:
- New section ## Checkpoints under ## Data model, listing all types + action matrix.
- Update ## SSE event types table: add checkpoint_required.
- Update ## Key architectural decisions: "Why non-blocking + user-gated in parallel?" (inspector is advisory; checkpoints are authoritative pauses).
- New gotchas:
  - max_job_duration_seconds — runs with very long legitimate LLM calls may spuriously trigger job_timeout.
  - superseded jobs are hidden from _maybe_complete_run's terminal check.
  - Retry does NOT cascade — downstream outputs may be stale. UI shows a warning.
README.md:
- New section "Human-in-the-loop checkpoints" after the existing auto_route section, briefly listing the five checkpoint types.
---
Files touched
PR1 (infra) — 8 files:
- apps/dispatcher/alembic/versions/007_add_checkpoint_fields.py (new)
- apps/dispatcher/app/checkpoints.py (new)
- apps/dispatcher/app/routes/checkpoints.py (new)
- apps/dispatcher/app/routes/__init__.py (register router)
- apps/dispatcher/app/main.py (dev trigger, if gated)
- apps/dispatcher/app/models.py (new fields)
- apps/dispatcher/app/dispatcher.py (_maybe_complete_run exclude superseded)
- apps/frontend/src/lib/types.ts, api.ts, components/SSEStream.tsx, components/RunView.tsx, components/JobCard.tsx, components/CheckpointCard.tsx (new)
PR2 (reviewer gate) — 2 files:
- apps/dispatcher/app/dispatcher.py (_handle_reviewer_completion)
- Optional apps/dispatcher/app/checkpoints.py (retry helper for reviewer type)
PR3 (remaining) — 5 files:
- apps/dispatcher/app/dispatcher.py (tester handler, parse-error trigger, provider-exhausted trigger)
- apps/dispatcher/app/scheduler.py (watchdog + task tracking)
- apps/dispatcher/app/config.py (max_job_duration_seconds)
- packages/agents/unit-tester.md, integration-tester.md (add verdict field if chosen)
- AGENTS.md, README.md
---
Open items to revisit when I leave plan mode
1. Tester verdict field: add to prompts, or derive from existing schema. (Low-stakes — will decide in PR3.)
2. revision_count is currently int — retries on reviewer blockers will push it past 1. Either repurpose as "number of revision cycles" (no cap) or add a separate user_retry_count. (Decide in PR2.)
3. Whether _dev_trigger_checkpoint ships to production or stays dev-only. (Probably gated by settings.debug_mode.)