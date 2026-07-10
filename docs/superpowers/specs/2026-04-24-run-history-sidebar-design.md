# Run History Sidebar — Design Spec

**Date:** 2026-04-24

## Context

Users submit tasks that become runs. Each run contains a DAG of agent jobs whose inputs and outputs are already persisted in Postgres (`job.input_context`, `job.output`). However, there is no way to navigate back to a previous run — navigating away loses access to it permanently. Runs can also be interrupted mid-execution waiting for human input (brainstorm chat, plan approval), with no way to return once the page is closed.

This feature adds a persistent left sidebar listing all past runs, so users can navigate to them and resume interrupted ones.

---

## Decisions

| Question | Decision |
|---|---|
| Sidebar layout | Persistent left sidebar (always visible) |
| "Continue" meaning | Resume interrupted runs (`awaiting_human_input`, `awaiting_approval`) only; completed/failed/running runs are read-only |
| Sidebar entry display | Status dot + task description truncated at 50 chars with ellipsis |
| New task entry point | "New Task" button at top of sidebar |
| Implementation approach | Minimal — sidebar nav + list endpoint, no schema changes |

---

## Backend

### New endpoint

**`GET /runs`** — added to `apps/dispatcher/app/routes/runs.py`

- Returns all runs sorted by `created_at DESC`
- Response shape per item: `{ id, task_description, status, created_at }`
- No pagination (run count is small)
- No schema changes or migrations required — all fields already exist on `Run`

---

## Frontend

### New type

**`apps/frontend/src/lib/types.ts`** — add:

```ts
export interface RunSummary {
  id: string;
  task_description: string;
  status: string;
  created_at: string;
}
```

### New API function

**`apps/frontend/src/lib/api.ts`** — add:

```ts
getRuns(): Promise<RunSummary[]>
// calls GET /runs, returns array sorted by created_at DESC
```

### New component

**`apps/frontend/src/components/RunSidebar.tsx`**

- Fetches `getRuns()` on mount; polls every 10 seconds
- "New Task" button at top → `router.push('/')`
- Each run entry:
  - Status dot colored by status (see below)
  - Task description truncated at 50 characters with a trailing ellipsis (…)
  - Click → `router.push('/runs/${run.id}')`
  - Active run highlighted (compare `run.id` to current URL segment)
- Width: 220px, fixed, scrollable

**Status dot colors:**

| Status | Color | Meaning |
|---|---|---|
| `running` | green pulse | Agents actively working |
| `awaiting_human_input` | amber pulse | Waiting for brainstorm chat input |
| `awaiting_approval` | amber pulse | Waiting for model review + approval (PlannerReview) |
| `completed` | muted gray check | Finished, read-only |
| `failed` | red × | Failed, read-only |
| `pending` | yellow dot | Not started yet |

`awaiting_*` states use amber (not green) to signal "needs your attention" — they require user action to continue.

### Layout change

**`apps/frontend/src/app/layout.tsx`** — update the content area to a two-column flex layout:

```
┌─────────────────────────────────────────────┐
│  header (sticky, full width)                │
├──────────────┬──────────────────────────────┤
│  RunSidebar  │  {children}                  │
│  (220px)     │  (flex-1, scrollable)        │
└──────────────┴──────────────────────────────┘
```

`RunSidebar` is rendered once in `layout.tsx` and persists across all page navigations.

---

## Routing

No new routes. Existing routes handle all cases:

- `/` — home with `TaskForm`; creating a run redirects to `/runs/{id}` as before
- `/runs/{id}` — `RunView`; handles all run states:
  - `running` — live SSE token streaming, read-only
  - `awaiting_human_input` — shows `BrainstormChat` for PM Q&A; user can respond and continue
  - `awaiting_approval` — shows `PlannerReview` component: each planned agent with its suggested model, token estimate, and complexity; user can change model selections then approve to start execution
  - `completed` / `failed` — read-only display of all job outputs

The sidebar's 10-second poll picks up newly created runs automatically.

**Resume note:** `RunView` already checks `run.status` on load to determine which component to render — `PlannerReview` for `awaiting_approval`, `BrainstormChat` for `awaiting_human_input`. No changes to RunView are needed for resume to work correctly when navigating from the sidebar.

---

## Files to modify

| File | Change |
|---|---|
| `apps/dispatcher/app/routes/runs.py` | Add `GET /runs` list endpoint |
| `apps/frontend/src/lib/types.ts` | Add `RunSummary` type |
| `apps/frontend/src/lib/api.ts` | Add `getRuns()` function |
| `apps/frontend/src/app/layout.tsx` | Add two-column layout with `RunSidebar` |

**New file:**

| File | Description |
|---|---|
| `apps/frontend/src/components/RunSidebar.tsx` | Persistent sidebar component |

---

## Verification

1. Start the stack: `docker compose up -d && cd apps/frontend && npm run dev`
2. Submit a task — the new run appears in the sidebar within 10 seconds
3. Navigate to `/` (New Task button) — sidebar remains visible
4. Navigate to a previous run by clicking it — `RunView` loads correctly
5. Open a run in `awaiting_human_input` state — brainstorm chat is active and resumable
6. Open a completed run — displays all job outputs, no resume UI shown
7. Open a failed run — displays job outputs up to the failure point
