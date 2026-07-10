# Fix: Planner Output Truncated → `planner_review` SSE Never Sent

## Problem

After a brainstorm session, clicking **Plan** in `auto_route` mode left the frontend on the same
page instead of showing the `PlannerReview` agent model-selection step.

## Root Cause

**Confirmed via DB query on run `2a9fea2d`.**

The planner job completed, but its `output` column contained `{"type": "raw", …}` instead of
`{"type": "subtask_list", …}`. The raw content ends mid-sentence with prose text — the JSON was
cut off before the closing `}`.

**Why it was cut off:**

`execute_job` calls the provider stream with `max_tokens=4096` hardcoded:

```python
actual_tokens = await provider.stream(model_id, prompt, 4096, run_id_str, job_id_str, on_token)
```

The planner generates a large `subtask_list` with detailed per-subtask descriptions
(5–10 subtasks × ~500 tokens each + overhead → well over 4096 tokens). The stream is cut off
before the JSON object closes.

**Why the frontend got stuck:**

In `dispatcher.py` the `planner_review` SSE path only fires when `output["type"] == "subtask_list"`:

```python
if job.role == "planner" and isinstance(output, dict) and output.get("type") == "subtask_list":
    if run.routing_mode == "auto_route":
        run.status = "awaiting_approval"
        await sse_manager.publish(run_id_str, "planner_review", {...})
```

Since the output type is `"raw"`, the branch is skipped, no SSE is published, and the frontend
stays frozen.

---

## Fix

**File:** `apps/dispatcher/app/dispatcher.py`

### Step 1 — Add `LARGE_OUTPUT_ROLES` constant (module-level)

Add near the top of the file after existing module-level constants:

```python
LARGE_OUTPUT_ROLES = {"planner", "project_manager", "solution_designer", "database_architect"}
```

### Step 2 — Use role-aware `max_tokens`

Replace the hardcoded `4096` in the `attempt_stream` inner call:

```python
# Before
actual_tokens = await provider.stream(model_id, prompt, 4096, run_id_str, job_id_str, on_token)

# After
role_max_tokens = 8192 if job.role in LARGE_OUTPUT_ROLES else 4096
actual_tokens = await provider.stream(model_id, prompt, role_max_tokens, run_id_str, job_id_str, on_token)
```

### Step 3 — Log a warning on JSON parse failure

In the JSON extraction block (after the `attempt_stream` try/except), replace the silent fallback:

```python
# Before
try:
    output = json.loads(full_text[full_text.find("{"):full_text.rfind("}") + 1])
except (ValueError, json.JSONDecodeError):
    output = {"type": "raw", "content": full_text}

# After
try:
    output = json.loads(full_text[full_text.find("{"):full_text.rfind("}") + 1])
except (ValueError, json.JSONDecodeError):
    log.warning(
        f"[PARSE_ERR ] run={run_id_str} job={job_id_str} role={job.role} "
        f"JSON parse failed — storing as raw (possible truncation at {len(full_text)} chars)"
    )
    output = {"type": "raw", "content": full_text}
```

### Step 4 — Write planner output to `logs/planner-logs/`

Inside the `if job.role == "planner"` block, immediately after the JSON parse, add:

```python
# Persist raw + parsed output for debugging
import pathlib as _pathlib
_log_dir = _pathlib.Path("/app/logs/planner-logs")
_log_dir.mkdir(parents=True, exist_ok=True)
_log_path = _log_dir / f"{run_id_str}.json"
with _log_path.open("w", encoding="utf-8") as _f:
    import json as _json
    _json.dump({
        "run_id": run_id_str,
        "job_id": job_id_str,
        "model": job.model,
        "raw": full_text,
        "parsed": output,
    }, _f, indent=2, ensure_ascii=False)
log.info(f"[PLAN_LOG  ] run={run_id_str} output written to {_log_path}")
```

The host path is `./logs/planner-logs/<run_id>.json` (via `./logs:/app/logs` volume mount).

---

## Files to Modify

| File | Change |
|---|---|
| `apps/dispatcher/app/dispatcher.py` | Steps 1–4 above |
| `AGENTS.md` | Add gotcha: check `logs/planner-logs/<run_id>.json` when debugging planner issues; examine logs first when asked |
| `CLAUDE.md` | Add: when user says examine logs, read `logs/` files first |

---

## Verification

| Check | How |
|---|---|
| Parse warning gone | Submit a task; no `[PARSE_ERR]` in logs for planner job |
| SSE received | `[REVIEW    ] run=... awaiting user approval for N subtask(s)` appears in logs |
| Frontend transitions | `PlannerReview` agent model-selection step is shown after clicking Plan |
| Log file created | `logs/planner-logs/<run_id>.json` exists with `"parsed": {"type": "subtask_list", …}` |

## Status

| Step | Status |
|---|---|
| Step 1 — `LARGE_OUTPUT_ROLES` constant | ✅ done |
| Step 2 — role-aware `max_tokens` | ✅ done |
| Step 3 — parse-error warning log | ✅ done |
| Step 4 — planner-logs file writer | ✅ done |
| AGENTS.md update | ✅ done |
| CLAUDE.md update | ✅ done |
