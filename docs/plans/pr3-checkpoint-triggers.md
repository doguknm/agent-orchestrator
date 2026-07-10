# PR3 — Human-in-the-loop Checkpoints: Tester / Parse / Provider / Watchdog Gates

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Wire the four remaining checkpoint trigger conditions (tester_failed, parse_error, provider_exhausted, job_timeout) so the run pauses and surfaces a decision card instead of silently failing.

**Architecture:** All four triggers call the existing `raise_checkpoint()` helper from `app/checkpoints.py` (built in PR1). Three triggers live entirely in `dispatcher.py`; the fourth (job_timeout) wraps the dispatch coroutine in `main.py` with `asyncio.wait_for` and calls a new `_handle_job_timeout` helper. No new files, no new API endpoints, no frontend changes — `CheckpointCard` already renders all checkpoint types generically.

**Tech Stack:** Python 3.12, FastAPI, SQLModel/asyncpg, asyncio

**Depends on:** PR1 (checkpoint infra), PR2 (reviewer gate — both already merged)

---

## Background: what each trigger does

| Trigger | Where it fires | Available actions |
|---|---|---|
| `tester_failed` | `execute_job` outer `except` when role is `unit_tester` / `integration_tester` and no debugger exists in the DAG | `retry`, `approve`, `abort` |
| `parse_error` | `execute_job` JSON parse `except` for non-infrastructure roles | `retry`, `abort` |
| `provider_exhausted` | `execute_job` fallback `else` clause when all providers exhausted | `retry_with_model`, `abort` |
| `job_timeout` | `dispatch_wrapper` in `main.py` catches `asyncio.TimeoutError` after `max_job_duration_seconds` | `retry`, `abort` |

**Infrastructure roles excluded from parse_error checkpoint** (already have special raw-output handling):
`planner`, `project_manager`, `token_inspector`, `context_summarizer`

---

## Key insertion points in `execute_job` (dispatcher.py)

```
execute_job(job_id, session)
│
├── try:  ← line 246 (outer)
│   │
│   ├── try:  ← line 269 (inner — provider section)
│   │   ├── try: primary provider  ← line 288
│   │   └── except primary_exc:
│   │       ├── for fallback in fallbacks:
│   │       │   └── try/except
│   │       └── else:
│   │           └── raise primary_exc  ← LINE 323  [CHANGE: provider_exhausted checkpoint + return]
│   │
│   ├── try: JSON parse  ← line 325
│   │   └── except (ValueError, JSONDecodeError):
│   │       └── output = {"type":"raw",...}  ← LINE 332  [CHANGE: parse_error checkpoint + return for non-infra roles]
│   │
│   ├── job.output = output  ← line 335
│   ├── job.status = "completed"  ← line 336
│   └── ... role handlers, _maybe_complete_run ...
│
└── except Exception as exc:  ← line 455 (outer)
    ├── job.status = "failed"  ← line 461
    ├── ...commit / SSE job_failed...
    ├── [ADD: tester_failed check here — before _maybe_complete_run]
    ├── _maybe_complete_run(...)  ← line 471
    └── [token_inspector handler]
```

---

## File Map

| File | Action |
|---|---|
| `apps/dispatcher/app/dispatcher.py` | Add `_TESTER_ROLES`, `_PARSE_CHECKPOINT_EXCLUDED` constants; add `_handle_tester_failure`, `_handle_job_timeout` functions; wire 3 in-line checkpoint calls |
| `apps/dispatcher/app/main.py` | Wrap `dispatch_wrapper` with `asyncio.wait_for`; call `_handle_job_timeout` on timeout |
| `AGENTS.md` | Update run execution steps, add log tag, add 2 gotchas |
| `README.md` | Add `[WATCHDOG]` log tag row |

---

## Task 1 — Add role-set constants and `_handle_tester_failure` helper

**Files:**
- Modify: `apps/dispatcher/app/dispatcher.py` (after `LARGE_OUTPUT_ROLES` constant, ~line 25)

- [ ] **Step 1.1 — Add constants after `LARGE_OUTPUT_ROLES`**

  Current (~line 25):
  ```python
  LARGE_OUTPUT_ROLES = {"planner", "project_manager", "solution_designer", "database_architect"}
  ```

  Add immediately after:
  ```python
  _TESTER_ROLES = frozenset({"unit_tester", "integration_tester"})
  _PARSE_CHECKPOINT_EXCLUDED = frozenset({"planner", "project_manager", "token_inspector", "context_summarizer"})
  ```

- [ ] **Step 1.2 — Add `_handle_tester_failure` function**

  Add this new function immediately after `_handle_reviewer_completion` (around line 533):

  ```python
  async def _handle_tester_failure(job: Job, session: AsyncSession, run_id_str: str) -> bool:
      """Raise a tester_failed checkpoint when a tester job errors and no debugger is in the DAG.

      Returns True if a checkpoint was raised (caller should skip _maybe_complete_run).
      """
      if job.role not in _TESTER_ROLES:
          return False
      result = await session.execute(select(Job).where(Job.run_id == job.run_id))
      all_jobs = result.scalars().all()
      has_active_debugger = any(
          j.role == "debugger" and j.status not in ("failed", "superseded", "cancelled")
          for j in all_jobs
      )
      if has_active_debugger:
          return False
      downstream = [
          j.index for j in all_jobs
          if job.index in (j.depends_on or []) and j.status in ("pending", "ready")
      ]
      await raise_checkpoint(
          job=job,
          checkpoint_type="tester_failed",
          context_summary=(
              f"{job.role.replace('_', ' ').title()} failed with no debugger in the DAG. "
              "Retry to re-run the tester, or approve to skip test coverage and continue."
          ),
          offending_output=None,
          available_actions=["retry", "approve", "abort"],
          downstream_job_indexes=downstream,
          session=session,
      )
      return True
  ```

- [ ] **Step 1.3 — Verify the file is syntactically valid**

  ```bash
  docker compose exec dispatcher python -c "import app.dispatcher"
  ```
  Expected: no output (silent success).

---

## Task 2 — Wire `tester_failed` in the outer except block

**Files:**
- Modify: `apps/dispatcher/app/dispatcher.py` (~line 455 — outer `except Exception as exc` block)

- [ ] **Step 2.1 — Locate the outer except block**

  Find the block that starts with:
  ```python
  except Exception as exc:
      duration_ms = int((time.perf_counter() - t0) * 1000)
      log.error(
          f"[JOB_ERROR ] run={run_id_str} job={job_id_str} "
          f"role={job.role} duration_ms={duration_ms} error={exc!r}"
      )
      job.status = "failed"
      job.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
      session.add(job)
      evt = SSEEvent(run_id=job.run_id, job_id=job.id, event_type="job_failed",
                     payload={"job_id": job_id_str, "error": str(exc)})
      session.add(evt)
      await session.commit()
      await sse_manager.publish(run_id_str, "job_failed",
                                {"job_id": job_id_str, "error": str(exc)})

      await _maybe_complete_run(job.run_id, session, run_id_str)

      # If the token_inspector job itself failed, still emit planner_review so the
      # user gets the approval screen (without a budget report).
      if job.role == "token_inspector":
          await _handle_inspector_completion(job, None, session, run_id_str)
  ```

- [ ] **Step 2.2 — For tester roles, raise checkpoint BEFORE marking job failed; skip `_maybe_complete_run` if checkpoint raised**

  Replace the entire outer except block with:

  ```python
  except Exception as exc:
      duration_ms = int((time.perf_counter() - t0) * 1000)
      log.error(
          f"[JOB_ERROR ] run={run_id_str} job={job_id_str} "
          f"role={job.role} duration_ms={duration_ms} error={exc!r}"
      )

      # Tester failure: pause run for human decision if no debugger exists.
      # Job stays "running" while checkpointed (consistent with other checkpoint types).
      if job.role in _TESTER_ROLES:
          raised = await _handle_tester_failure(job, session, run_id_str)
          if raised:
              return

      job.status = "failed"
      job.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
      session.add(job)
      evt = SSEEvent(run_id=job.run_id, job_id=job.id, event_type="job_failed",
                     payload={"job_id": job_id_str, "error": str(exc)})
      session.add(evt)
      await session.commit()
      await sse_manager.publish(run_id_str, "job_failed",
                                {"job_id": job_id_str, "error": str(exc)})

      await _maybe_complete_run(job.run_id, session, run_id_str)

      # If the token_inspector job itself failed, still emit planner_review so the
      # user gets the approval screen (without a budget report).
      if job.role == "token_inspector":
          await _handle_inspector_completion(job, None, session, run_id_str)
  ```

- [ ] **Step 2.3 — Verify syntax**

  ```bash
  docker compose exec dispatcher python -c "import app.dispatcher"
  ```
  Expected: silent success.

---

## Task 3 — Wire `parse_error` checkpoint in JSON parse except block

**Files:**
- Modify: `apps/dispatcher/app/dispatcher.py` (~line 325)

- [ ] **Step 3.1 — Locate the JSON parse block**

  Find (around line 325):
  ```python
          try:
              output = json.loads(full_text[full_text.find("{"):full_text.rfind("}") + 1])
          except (ValueError, json.JSONDecodeError):
              log.warning(
                  f"[PARSE_ERR ] run={run_id_str} job={job_id_str} role={job.role} "
                  f"JSON parse failed — storing as raw (possible truncation at {len(full_text)} chars)"
              )
              output = {"type": "raw", "content": full_text}
  ```

- [ ] **Step 3.2 — Replace the except body**

  Replace the except body (keep the try line and `output = json.loads(...)` unchanged):

  ```python
          try:
              output = json.loads(full_text[full_text.find("{"):full_text.rfind("}") + 1])
          except (ValueError, json.JSONDecodeError):
              log.warning(
                  f"[PARSE_ERR ] run={run_id_str} job={job_id_str} role={job.role} "
                  f"JSON parse failed — storing as raw (possible truncation at {len(full_text)} chars)"
              )
              if job.role not in _PARSE_CHECKPOINT_EXCLUDED:
                  result2 = await session.execute(select(Job).where(Job.run_id == job.run_id))
                  downstream = [
                      j.index for j in result2.scalars().all()
                      if job.index in (j.depends_on or []) and j.status in ("pending", "ready")
                  ]
                  await raise_checkpoint(
                      job=job,
                      checkpoint_type="parse_error",
                      context_summary=(
                          f"{job.role.replace('_', ' ').title()} returned unparseable JSON "
                          f"({len(full_text)} chars). Retry — the model may produce valid output on the next attempt."
                      ),
                      offending_output={"type": "raw", "content": full_text[:500]},
                      available_actions=["retry", "abort"],
                      downstream_job_indexes=downstream,
                      session=session,
                  )
                  return
              output = {"type": "raw", "content": full_text}
  ```

  Key points:
  - `return` exits `execute_job` cleanly (inside outer `try`, so outer `except` never fires)
  - Infrastructure roles still fall through to `output = {"type": "raw", ...}` (existing behaviour)
  - `offending_output` is truncated to 500 chars to keep the SSE payload small

- [ ] **Step 3.3 — Verify syntax**

  ```bash
  docker compose exec dispatcher python -c "import app.dispatcher"
  ```
  Expected: silent success.

---

## Task 4 — Wire `provider_exhausted` checkpoint in the fallback else clause

**Files:**
- Modify: `apps/dispatcher/app/dispatcher.py` (~line 322)

- [ ] **Step 4.1 — Locate the fallback else clause**

  Find (around line 322):
  ```python
                  log.warning(f"[FALLBACK  ] run={run_id_str} job={job_id_str} fallback provider {provider_id} also failed: {fallback_exc!r}")
                  continue
          else:
              raise primary_exc
  ```

- [ ] **Step 4.2 — Replace `raise primary_exc` with checkpoint + return**

  ```python
                  log.warning(f"[FALLBACK  ] run={run_id_str} job={job_id_str} fallback provider {provider_id} also failed: {fallback_exc!r}")
                  continue
          else:
              log.error(
                  f"[FALLBACK  ] run={run_id_str} job={job_id_str} "
                  f"role={job.role} all providers exhausted"
              )
              result2 = await session.execute(select(Job).where(Job.run_id == job.run_id))
              downstream = [
                  j.index for j in result2.scalars().all()
                  if job.index in (j.depends_on or []) and j.status in ("pending", "ready")
              ]
              await raise_checkpoint(
                  job=job,
                  checkpoint_type="provider_exhausted",
                  context_summary=(
                      f"{job.role.replace('_', ' ').title()} exhausted all configured providers. "
                      "Select a different model and retry, or abort the run."
                  ),
                  offending_output=None,
                  available_actions=["retry_with_model", "abort"],
                  downstream_job_indexes=downstream,
                  session=session,
              )
              return
  ```

  Key points:
  - `return` exits `execute_job` — job stays "running" while checkpointed
  - `retry_with_model` action causes `CheckpointCard` to show the model dropdown (frontend already handles this via `available_actions`)
  - The `else` fires when the for-loop finishes without a `break` (all fallbacks failed or list was empty)

- [ ] **Step 4.3 — Verify syntax**

  ```bash
  docker compose exec dispatcher python -c "import app.dispatcher"
  ```
  Expected: silent success.

---

## Task 5 — Add `_handle_job_timeout` and wire watchdog in `dispatch_wrapper`

**Files:**
- Modify: `apps/dispatcher/app/dispatcher.py` (add function after `_handle_tester_failure`)
- Modify: `apps/dispatcher/app/main.py` (update `dispatch_wrapper`)

- [ ] **Step 5.1 — Add `_handle_job_timeout` to `dispatcher.py`**

  Add this function directly after `_handle_tester_failure`:

  ```python
  async def _handle_job_timeout(job_id: UUID) -> None:
      """Raise a job_timeout checkpoint after dispatch_wrapper catches asyncio.TimeoutError.

      Opens a fresh session because the original session was rolled back on cancellation.
      """
      async with AsyncSessionLocal() as session:
          job = await session.get(Job, job_id)
          if job is None or job.checkpoint_reason is not None:
              return
          result = await session.execute(select(Job).where(Job.run_id == job.run_id))
          downstream = [
              j.index for j in result.scalars().all()
              if job.index in (j.depends_on or []) and j.status in ("pending", "ready")
          ]
          log.warning(
              f"[WATCHDOG  ] run={job.run_id} job={job_id} role={job.role} "
              f"exceeded {settings.max_job_duration_seconds}s — raising checkpoint"
          )
          await raise_checkpoint(
              job=job,
              checkpoint_type="job_timeout",
              context_summary=(
                  f"{job.role.replace('_', ' ').title()} exceeded the "
                  f"{settings.max_job_duration_seconds}s timeout. "
                  "Retry may succeed if the provider was temporarily slow."
              ),
              offending_output=None,
              available_actions=["retry", "abort"],
              downstream_job_indexes=downstream,
              session=session,
          )
  ```

- [ ] **Step 5.2 — Update `dispatch_wrapper` in `main.py`**

  Locate in the `lifespan` function in `apps/dispatcher/app/main.py`:

  ```python
      async def dispatch_wrapper(job_id):
          async with AsyncSessionLocal() as session:
              await execute_job(job_id, session)
  ```

  Replace with:

  ```python
      async def dispatch_wrapper(job_id):
          from app.dispatcher import _handle_job_timeout
          _timed_out = False
          async with AsyncSessionLocal() as session:
              try:
                  await asyncio.wait_for(
                      execute_job(job_id, session),
                      timeout=settings.max_job_duration_seconds,
                  )
              except asyncio.TimeoutError:
                  _timed_out = True
          if _timed_out:
              await _handle_job_timeout(job_id)
  ```

  Key points:
  - `asyncio.wait_for` cancels `execute_job` when the timeout fires (`CancelledError` propagates inside execute_job, exiting cleanly — the outer `except Exception` does NOT catch `CancelledError` in Python 3.8+)
  - The `async with AsyncSessionLocal()` exits after cancellation, rolling back any uncommitted changes
  - `_handle_job_timeout` opens a fresh session so the rolled-back state does not bleed in
  - `settings.max_job_duration_seconds` is already defined (PR1 added it to `config.py`)

- [ ] **Step 5.3 — Verify syntax on both files**

  ```bash
  docker compose exec dispatcher python -c "import app.dispatcher; import app.main"
  ```
  Expected: silent success.

---

## Task 6 — Smoke-test all four triggers end-to-end

This task verifies each trigger produces the correct DB + SSE state. Run after `docker compose up -d dispatcher` with the updated code mounted.

- [ ] **Step 6.1 — Rebuild/restart dispatcher**

  ```bash
  docker compose up -d dispatcher
  docker compose logs -f dispatcher
  ```
  Expected: `[STARTUP]` line, no import errors.

- [ ] **Step 6.2 — Verify parse_error: seed a run, manually trigger JSON parse failure**

  Start any run. In a second terminal, find a `running` job for a non-infrastructure role:
  ```bash
  docker compose exec postgres psql -U orchestrator -c \
    "SELECT id, run_id, role, status FROM jobs WHERE role NOT IN ('planner','token_inspector') AND status='running' LIMIT 1;"
  ```
  Force a checkpoint check by reading the run:
  ```bash
  curl -s http://localhost:8000/runs/<run_id> | jq .status
  ```

  For a deterministic test: update a completed job's output to raw to observe the existing SSE, then trigger a fresh run where the model is forced to fail JSON. The simpler verification is observing `[PARSE_ERR]` followed by a `checkpoint_required` SSE in the logs during a real run where the model truncates.

- [ ] **Step 6.3 — Verify provider_exhausted: POST to a checkpoint endpoint with bad job index**

  ```bash
  curl -s -X POST http://localhost:8000/runs/<any_run_id>/checkpoint/999/approve
  ```
  Expected: `409 Conflict` (job 999 is not at a checkpoint). This confirms the endpoint is reachable.

- [ ] **Step 6.4 — Verify tester_failed: manually set a tester job to trigger the handler**

  Using psql, find a run with a `unit_tester` or `integration_tester` job and no debugger job:
  ```bash
  docker compose exec postgres psql -U orchestrator -c \
    "SELECT r.id AS run_id, j.id AS job_id, j.index, j.role FROM runs r JOIN jobs j ON j.run_id=r.id WHERE j.role IN ('unit_tester','integration_tester') LIMIT 3;"
  ```

  The trigger fires during a real run when a tester job raises an exception (e.g. provider failure on a tester).

- [ ] **Step 6.5 — Verify job_timeout: lower the timeout and run a task**

  ```bash
  # Temporarily lower timeout to 5s to confirm the watchdog fires
  docker compose exec dispatcher sh -c "MAX_JOB_DURATION_SECONDS=5 uvicorn app.main:app --host 0.0.0.0 --port 8000"
  ```

  OR: edit `.env` temporarily → `MAX_JOB_DURATION_SECONDS=5` → `docker compose up -d dispatcher` → start a run → observe `[WATCHDOG]` log line and `run.status = awaiting_checkpoint` in DB.

  ```bash
  docker compose logs dispatcher | grep WATCHDOG
  ```
  Expected: `[WATCHDOG  ] run=... job=... role=... exceeded 5s — raising checkpoint`

  Restore default:
  ```bash
  # Remove MAX_JOB_DURATION_SECONDS from .env (default 300 applies)
  docker compose up -d dispatcher
  ```

---

## Task 7 — Update AGENTS.md

**Files:**
- Modify: `AGENTS.md`

- [ ] **Step 7.1 — Add `[WATCHDOG]` log tag to the log tags table**

  Find the log tags table row:
  ```
  | `[SUPERSEDE ]` | Old job row marked superseded after a retry |
  ```

  Add after it:
  ```
  | `[WATCHDOG  ]` | Job exceeded `max_job_duration_seconds`; timeout checkpoint raised |
  ```

- [ ] **Step 7.2 — Update "How a run executes" step 10 to mention tester and parse checkpoints**

  Find step 10 in the "How a run executes" section (currently ends with the reviewer gate description from PR2).

  Append to step 10:
  ```
  If a `unit_tester` or `integration_tester` job raises an unhandled exception and no `debugger` job exists in the DAG, `_handle_tester_failure()` raises a `tester_failed` checkpoint instead of marking the job failed — the run pauses for human decision (retry / approve-skip / abort).
  ```

- [ ] **Step 7.3 — Add a step 11 for the other three triggers**

  Add a new step 11 after step 10:

  ```
  11. Three additional checkpoint conditions fire during `execute_job`:
      - **`parse_error`**: if JSON extraction fails for any non-infrastructure role (not planner/pm/inspector/summarizer), the run is paused instead of storing raw output. Actions: retry, abort.
      - **`provider_exhausted`**: if the primary provider fails and all configured fallback providers also fail, the run is paused. Actions: retry_with_model (model dropdown), abort.
      - **`job_timeout`**: `dispatch_wrapper` in `main.py` wraps `execute_job` in `asyncio.wait_for(timeout=max_job_duration_seconds)`. On `TimeoutError`, `execute_job` is cancelled and `_handle_job_timeout()` opens a fresh session to raise the checkpoint. Actions: retry, abort.
  ```

- [ ] **Step 7.4 — Add two new gotchas**

  Append at the end of the "Known gotchas" section (after the current last numbered item):

  ```
  18. **`parse_error` checkpoint is only raised for non-infrastructure roles** — `planner`, `project_manager`, `token_inspector`, and `context_summarizer` are in `_PARSE_CHECKPOINT_EXCLUDED` and keep the existing raw-output fallback. This is intentional: the planner already has a separate log + recovery path, and the inspector is advisory (non-blocking by design).

  19. **`_handle_job_timeout` opens a new session — the original session is rolled back** — when `asyncio.wait_for` cancels `execute_job`, SQLAlchemy rolls back the session's pending transaction. Any mid-flight DB writes (e.g. model override written during fallback) are lost. The retried job starts fresh, which is correct. Do not attempt to reuse the original session in the timeout handler.
  ```

---

## Task 8 — Update README.md

**Files:**
- Modify: `README.md`

- [ ] **Step 8.1 — Add `[WATCHDOG]` to the log tags table**

  Find the log tags table row:
  ```
  | `[SUPERSEDE ]` | Old job row marked superseded after a retry |
  ```

  Add after it:
  ```
  | `[WATCHDOG  ]` | Job exceeded `max_job_duration_seconds`; timeout checkpoint raised |
  ```

---

## Verification checklist (full end-to-end after all tasks)

- [ ] `docker compose exec dispatcher python -c "import app.dispatcher; import app.main"` — no errors
- [ ] Start a run; it completes normally — no regression (`awaiting_checkpoint` never appears)
- [ ] Reviewer 2nd-pass gate (PR2) still fires when 2nd-pass reviewer returns `request_changes` — no regression
- [ ] `GET /runs/<id>` returns correct status during and after a normal run
- [ ] `docker compose logs dispatcher | grep WATCHDOG` — empty during a sub-300s run
- [ ] After lowering `MAX_JOB_DURATION_SECONDS=5` and running a task: `[WATCHDOG]` log line appears; `run.status` becomes `awaiting_checkpoint`; clicking Retry in UI starts a new job; clicking Abort marks run failed

---

## Open items (deferred to future PRs)

- **Soft tester failure**: add `verdict: pass | fail` to unit-tester and integration-tester output schemas so the LLM can self-report test generation problems (e.g. "code too ambiguous to test"). Currently only hard exceptions (job errors) trigger `tester_failed`.
- **`cancelled` status wiring**: reserved in the type system since PR1 — not yet used by any abort cascade.
- **Per-role timeout overrides via AppSetting**: `max_job_duration_seconds` is a global default. A future PR could query `AppSetting` for `job_timeout_{role}` overrides (e.g. a higher limit for `integration_tester`).
- **Dev-only `_dev_trigger_checkpoint` endpoint**: useful for manual QA of all five checkpoint types without a full run.
