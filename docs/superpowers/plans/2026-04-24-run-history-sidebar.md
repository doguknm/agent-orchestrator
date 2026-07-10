# Run History Sidebar Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a persistent left sidebar listing all past runs so users can navigate to previous runs and resume interrupted ones.

**Architecture:** Add a `GET /runs` list endpoint to the FastAPI backend. Add a `RunSidebar` client component that polls the endpoint every 10 seconds and renders a status-dot + truncated description per run. Mount the sidebar once in `layout.tsx` so it persists across all page navigations.

**Tech Stack:** FastAPI + SQLAlchemy (backend), Next.js App Router, React hooks, Tailwind CSS (frontend).

---

## File Map

| Action | File | What changes |
|---|---|---|
| Modify | `apps/dispatcher/app/routes/runs.py` | Add `GET /runs` list endpoint |
| Modify | `apps/frontend/src/lib/types.ts` | Add `RunSummary` interface |
| Modify | `apps/frontend/src/lib/api.ts` | Add `getRuns()` function |
| Create | `apps/frontend/src/components/RunSidebar.tsx` | Persistent sidebar component |
| Modify | `apps/frontend/src/app/layout.tsx` | Two-column layout with sidebar |

---

### Task 1: Backend — Add GET /runs list endpoint

**Files:**
- Modify: `apps/dispatcher/app/routes/runs.py`

- [ ] **Step 1: Add the list endpoint**

Open `apps/dispatcher/app/routes/runs.py`. After the closing brace of the `create_run` function (after line 52), insert this new route **before** the `get_run` route:

```python
@router.get("")
async def list_runs(session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(Run).order_by(Run.created_at.desc())
    )
    return result.scalars().all()
```

The full import block at the top of the file already has `select` and `AsyncSession` — no new imports needed.

- [ ] **Step 2: Verify the endpoint responds**

Make sure the dispatcher container is running:
```bash
docker compose up -d dispatcher
```

Then call the new endpoint:
```bash
curl -s http://localhost:8000/runs | python3 -m json.tool
```

Expected: a JSON array (empty `[]` if no runs exist, or a list of run objects sorted newest first).

If you get a 404, the container hasn't reloaded yet — wait 2 seconds (uvicorn hot-reloads on file change via the volume mount) and retry.

- [ ] **Step 3: Commit**

```bash
git add apps/dispatcher/app/routes/runs.py
git commit -m "feat: add GET /runs list endpoint sorted by created_at desc"
```

---

### Task 2: Frontend — RunSummary type + getRuns() API function

**Files:**
- Modify: `apps/frontend/src/lib/types.ts`
- Modify: `apps/frontend/src/lib/api.ts`

- [ ] **Step 1: Add RunSummary type to types.ts**

At the end of `apps/frontend/src/lib/types.ts`, append:

```typescript
export interface RunSummary {
  id: string;
  task_description: string;
  status: string;
  created_at: string;
}
```

- [ ] **Step 2: Add getRuns() to api.ts**

In `apps/frontend/src/lib/api.ts`, add the import for `RunSummary` to the existing import line at line 1:

```typescript
import { ApiKeyStatus, CreateRunRequest, Job, ProviderInfo, Run, RunSummary, TokenHistoryEntry, TokenLimit } from "./types";
```

Then append `getRuns()` after the last function in the file:

```typescript
export async function getRuns(): Promise<RunSummary[]> {
  const res = await fetch(`${BASE}/runs`);
  if (!res.ok) throw new Error(`getRuns failed: ${res.status}`);
  return res.json();
}
```

- [ ] **Step 3: Verify TypeScript compiles**

```bash
cd apps/frontend && npx tsc --noEmit
```

Expected: no errors. If you see `RunSummary not found`, check the import line in `api.ts`.

- [ ] **Step 4: Commit**

```bash
git add apps/frontend/src/lib/types.ts apps/frontend/src/lib/api.ts
git commit -m "feat: add RunSummary type and getRuns() API function"
```

---

### Task 3: Create RunSidebar component

**Files:**
- Create: `apps/frontend/src/components/RunSidebar.tsx`

- [ ] **Step 1: Create the component file**

Create `apps/frontend/src/components/RunSidebar.tsx` with this content:

```typescript
"use client";

import { useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import { getRuns } from "@/lib/api";
import type { RunSummary } from "@/lib/types";

function StatusDot({ status }: { status: string }) {
  if (status === "running") {
    return <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse flex-shrink-0" />;
  }
  if (status === "awaiting_human_input" || status === "awaiting_approval") {
    return <span className="w-2 h-2 rounded-full bg-amber-500 animate-pulse flex-shrink-0" />;
  }
  if (status === "completed") {
    return <span className="w-2 h-2 rounded-full bg-gray-500 flex-shrink-0" />;
  }
  if (status === "failed") {
    return <span className="w-2 h-2 rounded-full bg-red-500 flex-shrink-0" />;
  }
  // pending or unknown
  return <span className="w-2 h-2 rounded-full bg-yellow-500 flex-shrink-0" />;
}

function truncate(text: string): string {
  return text.length > 50 ? text.slice(0, 50) + "…" : text;
}

export default function RunSidebar() {
  const router = useRouter();
  const pathname = usePathname();
  const [runs, setRuns] = useState<RunSummary[]>([]);

  const activeRunId = pathname.startsWith("/runs/") ? pathname.split("/")[2] : null;

  useEffect(() => {
    getRuns().then(setRuns).catch(() => {});
    const interval = setInterval(() => {
      getRuns().then(setRuns).catch(() => {});
    }, 10_000);
    return () => clearInterval(interval);
  }, []);

  return (
    <aside className="w-[220px] flex-shrink-0 border-r border-border flex flex-col sticky top-12 h-[calc(100vh-3rem)] overflow-hidden">
      <div className="p-3 border-b border-border flex-shrink-0">
        <button
          onClick={() => router.push("/")}
          className="w-full text-xs font-medium bg-primary text-primary-foreground rounded px-3 py-2 hover:bg-primary/90 transition-colors"
        >
          + New Task
        </button>
      </div>
      <div className="flex-1 overflow-y-auto">
        {runs.length === 0 && (
          <p className="text-xs text-muted-foreground p-3">No runs yet</p>
        )}
        {runs.map((run) => (
          <button
            key={run.id}
            onClick={() => router.push(`/runs/${run.id}`)}
            className={`w-full flex items-center gap-2 px-3 py-2 text-left hover:bg-accent transition-colors ${
              run.id === activeRunId ? "bg-accent" : ""
            }`}
          >
            <StatusDot status={run.status} />
            <span className="text-xs text-foreground leading-tight min-w-0 overflow-hidden text-ellipsis whitespace-nowrap">
              {truncate(run.task_description)}
            </span>
          </button>
        ))}
      </div>
    </aside>
  );
}
```

**Why `sticky top-12 h-[calc(100vh-3rem)]`:** The header is `h-12` (3rem). Making the sidebar sticky below the header and exactly `100vh - 3rem` tall ensures it fills the visible area without requiring a fixed-height parent. The internal list uses `overflow-y-auto` to scroll when runs exceed the height.

- [ ] **Step 2: Verify TypeScript compiles**

```bash
cd apps/frontend && npx tsc --noEmit
```

Expected: no errors.

- [ ] **Step 3: Commit**

```bash
git add apps/frontend/src/components/RunSidebar.tsx
git commit -m "feat: add RunSidebar component with status dots and 10s polling"
```

---

### Task 4: Update layout.tsx to mount the sidebar

**Files:**
- Modify: `apps/frontend/src/app/layout.tsx`

- [ ] **Step 1: Add RunSidebar import**

In `apps/frontend/src/app/layout.tsx`, add the import after the existing imports (after line 6):

```typescript
import RunSidebar from "@/components/RunSidebar";
```

- [ ] **Step 2: Replace the content area with two-column layout**

Replace the current `<main>` line:
```typescript
          <main className="flex-1">{children}</main>
```

With:
```typescript
          <div className="flex flex-1">
            <RunSidebar />
            <main className="flex-1">{children}</main>
          </div>
```

The full updated `layout.tsx` should look like this:

```typescript
import type { Metadata } from "next";
import { Inter } from "next/font/google";
import Link from "next/link";
import { Settings, BookOpen } from "lucide-react";
import RunSidebar from "@/components/RunSidebar";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "myProjectTeam",
  description: "Multi-agent software development orchestrator",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className={inter.className} suppressHydrationWarning>
        <div className="min-h-screen flex flex-col">
          <header className="sticky top-0 z-50 border-b border-border bg-background/95 backdrop-blur">
            <div className="max-w-6xl mx-auto px-6 h-12 flex items-center justify-between">
              <Link href="/" className="text-sm font-semibold text-foreground hover:text-muted-foreground transition-colors">
                myProjectTeam
              </Link>
              <div className="flex items-center gap-2">
                <Link
                  href="/docs"
                  className="text-muted-foreground hover:text-foreground transition-colors p-1 rounded"
                  aria-label="Documentation"
                >
                  <BookOpen size={18} />
                </Link>
                <Link
                  href="/settings"
                  className="text-muted-foreground hover:text-foreground transition-colors p-1 rounded"
                  aria-label="Settings"
                >
                  <Settings size={18} />
                </Link>
              </div>
            </div>
          </header>
          <div className="flex flex-1">
            <RunSidebar />
            <main className="flex-1">{children}</main>
          </div>
        </div>
      </body>
    </html>
  );
}
```

- [ ] **Step 3: Start the frontend dev server and visually verify**

```bash
cd apps/frontend && npm run dev
```

Open http://localhost:3000 in a browser. You should see:
- A 220px sidebar on the left with a "+ New Task" button at the top
- "No runs yet" text if the DB is empty
- The main content (TaskForm) on the right taking remaining width
- The sidebar persists when navigating to Settings (`/settings`) or Docs (`/docs`)

- [ ] **Step 4: Submit a test task and verify it appears in the sidebar**

Submit any task via the TaskForm. After the run is created and you're redirected to `/runs/{id}`:
- The new run should appear in the sidebar within 10 seconds (next poll cycle)
- The active run entry should be highlighted (bg-accent)
- The status dot should pulse green while the run is in progress
- The task description should be truncated to 50 chars if long

- [ ] **Step 5: Verify TypeScript compiles**

```bash
cd apps/frontend && npx tsc --noEmit
```

Expected: no errors.

- [ ] **Step 6: Commit**

```bash
git add apps/frontend/src/app/layout.tsx
git commit -m "feat: mount RunSidebar in root layout for persistent run history nav"
```

---

### Task 5: End-to-end verification

- [ ] **Step 1: Verify GET /runs returns correct data**

```bash
curl -s http://localhost:8000/runs | python3 -c "
import json, sys
runs = json.load(sys.stdin)
print(f'Total runs: {len(runs)}')
for r in runs[:3]:
    print(f\"  {r['status']:25s}  {r['task_description'][:50]}\")
"
```

Expected: runs printed newest-first.

- [ ] **Step 2: Test navigation to an old run**

In the sidebar, click a completed run. Expected:
- URL changes to `/runs/{id}`
- RunView loads showing all job outputs
- No SSE reconnection error in browser console

- [ ] **Step 3: Test "+ New Task" button**

While on `/runs/{id}`, click "+ New Task". Expected:
- URL changes to `/`
- TaskForm renders in the main area
- Sidebar remains visible with run history intact
- No run entry is highlighted (no active run)

- [ ] **Step 4: Test resuming an awaiting_approval run (if available)**

If you have a run in `awaiting_approval` status in the sidebar (amber pulsing dot), click it. Expected:
- Navigates to `/runs/{id}`
- PlannerReview component is shown (model selection table + approve button)
- Run is still functional — you can approve and execution continues

- [ ] **Step 5: Verify sidebar on docs and settings pages**

Navigate to `/docs` and `/settings`. Expected: sidebar is present on both pages.
