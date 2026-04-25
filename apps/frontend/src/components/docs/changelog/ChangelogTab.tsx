interface ChangelogEntry {
  date: string
  title: string
  items: { tag: "new" | "changed" | "fixed" | "deprecated"; text: string }[]
}

const CHANGELOG: ChangelogEntry[] = [
  {
    date: "2026-04-25",
    title: "Human-in-the-loop Checkpoints",
    items: [
      {
        tag: "new",
        text: "awaiting_checkpoint run status — a run pauses in this state when the dispatcher raises a checkpoint. The user must approve, retry, or abort before the pipeline can continue.",
      },
      {
        tag: "new",
        text: "5 checkpoint types: reviewer_blockers (2nd-pass reviewer still has blockers), tester_failed (test job raised an exception with no debugger in the DAG), parse_error (JSON extraction failed for a non-infrastructure role), provider_exhausted (all configured LLM providers failed), job_timeout (job exceeded max_job_duration_seconds watchdog).",
      },
      {
        tag: "new",
        text: "3 checkpoint API endpoints: POST /runs/{id}/checkpoint/{job_index}/approve (resume pipeline), POST /runs/{id}/checkpoint/{job_index}/retry (supersede the paused job and re-run it, optional body: { model }), POST /runs/{id}/checkpoint/{job_index}/abort (fail the run).",
      },
      {
        tag: "new",
        text: "CheckpointCard UI component — renders on RunView when run.status === awaiting_checkpoint. Shows checkpoint type, context summary, offending output (collapsible), and action buttons. reviewer_blockers and tester_failed offer Retry / Approve & continue / Abort; provider_exhausted adds a model selector for retry_with_model.",
      },
      {
        tag: "new",
        text: "Job fields checkpoint_reason (TEXT NULL), superseded_by (UUID FK), retry_of (UUID FK) — added by DB migration 007. checkpoint_reason records which gate paused the job; superseded_by and retry_of link old and new job rows after a retry.",
      },
      {
        tag: "new",
        text: "max_job_duration_seconds config setting (default 300s) — watchdog timeout per job. When exceeded, asyncio.wait_for cancels execute_job and _handle_job_timeout raises a job_timeout checkpoint.",
      },
      {
        tag: "new",
        text: "Log tags: [CHECKPOINT] (run paused or resolved), [RETRY     ] (new job row created on retry), [SUPERSEDE ] (old job row marked superseded), [WATCHDOG  ] (job exceeded timeout).",
      },
      {
        tag: "changed",
        text: "Reviewer 2nd-pass: when the revision-pass reviewer (revision_count=1, retry_of=None) still returns request_changes, the run now pauses with a reviewer_blockers checkpoint instead of silently continuing. The retry_of guard prevents infinite checkpoint loops when the user retries.",
      },
      {
        tag: "changed",
        text: "Tester failure handling: when unit_tester or integration_tester raises an unhandled exception and no active debugger job exists in the DAG, the run now pauses with a tester_failed checkpoint instead of immediately marking the run failed.",
      },
      {
        tag: "changed",
        text: "RunSidebar: amber pulse dot now shown for awaiting_checkpoint runs (same urgency indicator as awaiting_approval).",
      },
    ],
  },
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
  {
    date: "2026-04-23",
    title: "Agent System v2",
    items: [
      {
        tag: "new",
        text: "unit_tester (gemini-2.0-flash) — isolated unit tests with mocks, no DB or network. Runs in parallel with integration_tester.",
      },
      {
        tag: "new",
        text: "integration_tester (gemini-2.5-pro) — API route tests against real Postgres, SSE stream validation, scheduler behaviour, FOR UPDATE SKIP LOCKED coverage. Runs in parallel with unit_tester.",
      },
      {
        tag: "new",
        text: "context_summarizer (gemini-2.0-flash) — auto-injected by the dispatcher when a job's dependency payload exceeds 15 KB. Compresses upstream outputs to under 5 KB preserving all schema, API contracts, and security findings. Never manually added to the DAG.",
      },
      {
        tag: "new",
        text: "documentation_writer (gpt-4o-mini) — optional final DAG node. Reads developer and devops outputs and produces README.md, docs/api-reference.md, and docs/deployment.md.",
      },
      {
        tag: "new",
        text: "Reviewer → developer feedback loop: when reviewer_backend or reviewer_frontend returns request_changes, the dispatcher automatically spawns a revision developer job + second-pass reviewer. revision_count guard prevents infinite loops.",
      },
      {
        tag: "changed",
        text: "reviewer_frontend model upgraded: openai/gpt-4o-mini → openai/gpt-4o. Code review requires the same reasoning depth as backend review.",
      },
      {
        tag: "changed",
        text: "devops (early mode) now enforces quantitative risk thresholds: write amplification > 10 = HIGH, SSE connections > 500 = HIGH / > 1000 = CRITICAL, LLM memory > 4 GB = CRITICAL, pool utilisation > 80% = HIGH.",
      },
      {
        tag: "changed",
        text: "All agents: context contracts added. Agents explicitly state their expected payload size (< 20 KB default) and emit a truncation note when exceeded.",
      },
      {
        tag: "changed",
        text: "Planner: explicit role allowlist enforced. Only the 14 documented roles are valid — the planner can no longer hallucinate new role names.",
      },
      {
        tag: "changed",
        text: "backend_developer and frontend_developer: revision task note added. When dependencies_output contains a review_result with verdict request_changes, the agent applies findings as surgical fixes rather than rewriting from scratch.",
      },
      {
        tag: "deprecated",
        text: "tester.md — replaced by unit_tester.md + integration_tester.md. Original file renamed to tester.md.deprecated.",
      },
      {
        tag: "new",
        text: "DB migration 004: adds revision_count INTEGER NOT NULL DEFAULT 0 to the jobs table.",
      },
      {
        tag: "new",
        text: "config.py: CONTEXT_SUMMARIZER_THRESHOLD_KB setting (default 15) controls auto-injection threshold.",
      },
    ],
  },
]

const TAG_STYLES: Record<ChangelogEntry["items"][0]["tag"], string> = {
  new:        "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
  changed:    "bg-blue-500/15 text-blue-400 border-blue-500/30",
  fixed:      "bg-amber-500/15 text-amber-400 border-amber-500/30",
  deprecated: "bg-zinc-500/15 text-zinc-400 border-zinc-500/30",
}

export function ChangelogTab() {
  return (
    <div className="flex flex-col gap-10 max-w-3xl">
      {CHANGELOG.map((entry) => (
        <div key={entry.date} className="flex flex-col gap-4">
          {/* Date + title */}
          <div className="flex items-baseline gap-3">
            <span className="font-mono text-sm font-semibold text-foreground">
              {entry.date}
            </span>
            <span className="text-sm text-muted-foreground">{entry.title}</span>
          </div>

          {/* Items */}
          <ul className="flex flex-col gap-3">
            {entry.items.map((item, i) => (
              <li key={i} className="flex items-start gap-3">
                <span
                  className={[
                    "mt-0.5 shrink-0 inline-flex items-center px-1.5 py-0.5 rounded border text-[10px] font-semibold uppercase tracking-wide",
                    TAG_STYLES[item.tag],
                  ].join(" ")}
                >
                  {item.tag}
                </span>
                <span className="text-sm text-muted-foreground leading-relaxed">
                  {item.text}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  )
}
