# Manual Stop/Intercept + Per-Role Timeout Warnings

> **Date:** 2026-04-25
> **Status:** Approved — ready for implementation plan

---

## Context

Two gaps in the current human-in-the-loop system:

1. Checkpoints only fire on **error conditions** (reviewer blocker, test failure, parse error, provider exhaustion, watchdog timeout). Users have no way to proactively stop a running job they distrust, or intercept a pending job before it starts with the wrong model.

2. The global 5-minute hard timeout (`max_job_duration_seconds = 300`) auto-pauses the run when a slow-but-correct agent (e.g. Gemini 2.5 Pro on a complex backend) simply takes longer than expected. There is no non-blocking warning option and no per-role threshold.

**Intended outcome:** Users can stop or intercept any of the five stoppable roles at any time. Timeout behaviour switches to an alert-first model — a configurable per-role warning fires, the job keeps running, and a high-threshold hard stop remains as a safety net.

---

## Stoppable Roles

```python
STOPPABLE_ROLES = frozenset({
    "planner",
    "token_inspector",
    "database_architect",
    "backend_developer",
    "frontend_developer",
})
```

---

## Architecture & Data Flow

### Manual Stop/Intercept

A single endpoint `POST /runs/{id}/jobs/{job_index}/stop` handles both cases by checking `job.status`:

- **`running`** → cancels the asyncio task, raises a `user_stop` checkpoint. Actions: `["retry", "abort"]`.
- **`pending` / `ready`** → raises `user_stop` checkpoint directly without executing. Actions: `["approve", "retry_with_model", "abort"]`.

The `approve` action on an intercepted pending job calls the existing `resolve_checkpoint_approve`, which promotes ready jobs and resumes the run — the intercepted job will execute normally. The `retry_with_model` action calls `resolve_checkpoint_retry(job, model_override=...)`, which supersedes the old job and creates a new one with the chosen model.

### Task Registry

`main.py` holds two module-level structures:

```python
_running_tasks: dict[UUID, asyncio.Task] = {}   # job_id → asyncio.Task
_user_stop_requested: set[UUID] = set()          # jobs explicitly stopped by user
```

`dispatch_wrapper` registers `asyncio.current_task()` on entry and removes it on exit (in `finally`). The stop endpoint looks up the task and calls `.cancel()` after adding the job ID to `_user_stop_requested`.

In the `CancelledError` handler inside `dispatch_wrapper`: if `job_id in _user_stop_requested`, set `_user_stopped = True` — do **not** reset to `ready`, do **not** re-raise. After the session closes, call `_handle_user_stop(job_id)`. Otherwise (shutdown): existing behaviour — reset to `ready` and re-raise.

### Timeout Warning (alert-only)

`dispatch_wrapper` spawns `_timeout_watcher(job_id)` as a side task alongside `execute_job`. The watcher:

1. Reads `timeout_warning_seconds_<role>` from AppSetting; falls back to `settings.job_timeout_warning_seconds` (default 300 s).
2. `await asyncio.sleep(threshold)`.
3. Emits `job_timeout_warning` SSE: `{job_id, role, threshold_seconds}`.
4. If the job finishes first, `dispatch_wrapper`'s `finally` block cancels the watcher silently.

The existing hard-stop watchdog (`asyncio.wait_for` + `_handle_job_timeout`) stays in place, but `max_job_duration_seconds` default rises from 300 → 1800 s (30-minute safety net).

---

## Files to Change

### Backend

#### `apps/dispatcher/app/config.py`
- Add: `job_timeout_warning_seconds: int = 300`
- Change default: `max_job_duration_seconds: int = 1800`

#### `apps/dispatcher/app/main.py`
- Add module-level `_running_tasks: dict[UUID, asyncio.Task] = {}` and `_user_stop_requested: set[UUID] = set()`.
- Update `dispatch_wrapper`:
  - Register `asyncio.current_task()` in `_running_tasks[job_id]` on entry; remove in `finally`.
  - Spawn `asyncio.create_task(_timeout_watcher(job_id))` as `watcher_task`; cancel in `finally`.
  - Update `CancelledError` handler: check `job_id in _user_stop_requested` → set `_user_stopped = True` (no reset, no re-raise). Else: existing shutdown path.
  - After session block: `if _user_stopped: await _handle_user_stop(job_id)`.
- Add import: `from app.dispatcher import _handle_user_stop, _timeout_watcher`.

#### `apps/dispatcher/app/dispatcher.py`
- Add constant after `_TESTER_ROLES`:
  ```python
  STOPPABLE_ROLES = frozenset({
      "planner", "token_inspector", "database_architect",
      "backend_developer", "frontend_developer",
  })
  ```
- Add `_handle_user_stop(job_id: UUID) -> None` after `_handle_job_timeout`:
  - Opens fresh `AsyncSessionLocal`.
  - Guard: `job is None or job.checkpoint_reason is not None or job.status in ("completed","failed","superseded")` → return.
  - Queries downstream `pending`/`ready` jobs.
  - Logs `[USER_STOP ]`.
  - Calls `raise_checkpoint(job, checkpoint_type="user_stop", available_actions=["retry","abort"], ...)`.
- Add `_timeout_watcher(job_id: UUID) -> None` coroutine after `_handle_user_stop`:
  - Opens session, reads `job.role` and `job.run_id`.
  - Looks up `timeout_warning_seconds_<role>` from AppSetting; falls back to `settings.job_timeout_warning_seconds`.
  - `await asyncio.sleep(threshold)`.
  - Publishes `job_timeout_warning` SSE: `{job_id, role, threshold_seconds}`.
  - `except asyncio.CancelledError: return`.

#### `apps/dispatcher/app/routes/jobs.py`
- Add `StopJobRequest(BaseModel)`: `model: str | None = None`.
- Add `POST /runs/{run_id}/jobs/{job_index}/stop` endpoint:
  - Fetch job by `run_id` + `index`; 404 if not found.
  - 400 if `job.role not in STOPPABLE_ROLES` or status is terminal.
  - **Running**: add `job.id` to `_user_stop_requested`, call `task.cancel()`; return `{"status": "stopping"}`.
  - **Pending/ready**: call `raise_checkpoint` with `available_actions=["approve","retry_with_model","abort"]`; return `{"status": "intercepted"}`.
- Import `_running_tasks`, `_user_stop_requested` from `app.main`; import `STOPPABLE_ROLES` from `app.dispatcher`; import `raise_checkpoint` from `app.checkpoints`.

#### `apps/dispatcher/app/checkpoints.py`
- No changes — all four resolution functions work as-is for `user_stop`.

### Frontend

#### `apps/frontend/src/lib/types.ts`
- Add `"user_stop"` to `CheckpointType` union.
- Export `STOPPABLE_ROLES` constant:
  ```typescript
  export const STOPPABLE_ROLES = new Set([
    "planner", "token_inspector", "database_architect",
    "backend_developer", "frontend_developer",
  ])
  ```

#### `apps/frontend/src/lib/api.ts`
- Add:
  ```typescript
  export function stopJob(runId: string, jobIndex: number, model?: string) {
    return fetch(`${API_URL}/runs/${runId}/jobs/${jobIndex}/stop`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model: model ?? null }),
    })
  }
  ```

#### `apps/frontend/src/components/JobCard.tsx`
- Import `STOPPABLE_ROLES` from `lib/types` and `stopJob` from `lib/api`.
- For jobs where `STOPPABLE_ROLES.has(job.role)`:
  - `status === "running"` → small "Stop" button (red-tinted ghost) in card header. Calls `stopJob(runId, job.index)`, then triggers run refresh.
  - `status === "pending" || status === "ready"` → small "Intercept" button (amber-tinted ghost). Same call.
- No button for other statuses or non-stoppable roles.

#### `apps/frontend/src/components/CheckpointCard.tsx`
- Add `user_stop` to the type label/description map:
  - If `available_actions.includes("approve")` (intercept path): label **"Job Intercepted"**, description "This job was intercepted before execution. Approve to run as planned, change the model, or abort."
  - Else (running stop): label **"Job Stopped"**, description "This job was manually stopped. Retry to re-run it or abort the run."

#### `apps/frontend/src/components/settings/JobTimeouts.tsx` *(new file)*
- Table of stoppable roles with an editable "Warning threshold (min)" column.
- Reads: AppSetting keys `timeout_warning_seconds_<role>` via existing `GET /settings`.
- Writes: `POST /settings` with key/value pairs (value stored as seconds).
- Same edit-in-place pattern as `TokenLimits.tsx`.

#### `apps/frontend/src/app/settings/page.tsx`
- Add "Job Timeouts" tab rendering `<JobTimeouts />`.

---

## New API Endpoint

| Method | Path | Description |
|---|---|---|
| `POST` | `/runs/{id}/jobs/{job_index}/stop` | Stop a running job or intercept a pending one. Body: `{ model?: string }` |

---

## Config Changes

| Setting | Old default | New default | Notes |
|---|---|---|---|
| `max_job_duration_seconds` | 300 | 1800 | Hard stop — now a 30-min safety net |
| `job_timeout_warning_seconds` | — | 300 | NEW: global fallback alert threshold |

Per-role overrides: AppSetting key `timeout_warning_seconds_<role>` (value in seconds).

---

## Documentation Updates

- **`README.md`**: Add stop endpoint to API table; update `max_job_duration_seconds` default; add `job_timeout_warning_seconds`.
- **`AGENTS.md`**: Update config table; add gotcha — "`_user_stop_requested` set is required to distinguish user-stop CancelledError from shutdown CancelledError in `dispatch_wrapper`".

---

## Verification

1. **Stop running job** — start a run, wait for `backend_developer` to start, click Stop → `run.status = awaiting_checkpoint`, CheckpointCard shows "Job Stopped" with Retry/Abort. Click Retry → new job row, run resumes.
2. **Intercept pending job** — start a run, click Intercept on a `pending` `database_architect` job → CheckpointCard shows "Job Intercepted" with Approve/Change model/Abort. Approve → job runs normally. Change model → job runs with new model.
3. **Timeout warning** — set `timeout_warning_seconds_backend_developer = 5` via Settings → Job Timeouts. Start a run; after 5 s, yellow warning banner appears on the card. Job keeps running.
4. **Hard stop still works** — temporarily set `max_job_duration_seconds = 10`; confirm `job_timeout` checkpoint fires after 10 s.
5. **Shutdown safety** — `docker compose restart dispatcher` mid-run; jobs reset to `ready`, not stuck in `running`.
6. **Non-stoppable role** — Stop on a `devops` job returns 400; no button shown in UI.
