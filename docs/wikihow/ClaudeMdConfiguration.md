# CLAUDE.md Configuration Guide

How to write a `CLAUDE.md` file that improves AI coding-assistant behavior across
Claude Code, OpenAI Codex, Gemini CLI, and OpenCode.

This guide combines the four behavioral principles from
[forrestchang/andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills)
(derived from Andrej Karpathy's observations on LLM coding pitfalls) with a
project-specific structure pattern. Worked examples are drawn from this
repository's own `CLAUDE.md`.

---

## 1. What CLAUDE.md Is, and Why Every Repo Should Have One

`CLAUDE.md` is a cross-tool memory file. It is auto-discovered at session start
by Claude Code, OpenAI Codex, Gemini CLI, and OpenCode — before any user message
is processed. Every rule written in it is in effect for the entire session without
the user having to repeat it.

It serves two jobs:

1. **Project context** — stack summary, key file locations, critical patterns,
   development workflow. Replaces the "let me explain the project first" overhead
   at the start of every session.

2. **Behavioral rules** — the four Karpathy principles that directly counter the
   most common LLM coding failure modes: wrong assumptions, overcomplication,
   scope creep, and weak success criteria.

`CLAUDE.md` is intentionally smaller and more durable than an architecture
reference doc (`AGENTS.md` in this repo). It carries rules that should never go
stale. Architecture details — data model fields, SSE event types, numbered
gotchas, run execution flow — belong in the architecture doc, not here.

---

## 2. Origin: Karpathy's Four Problems, Four Principles

Andrej Karpathy identified four failure modes that occur consistently across
all LLM coding assistants:

| Problem | Principle that addresses it |
|---|---|
| Models make wrong assumptions and run with them without checking | **Think Before Coding** |
| Models overcomplicate code, bloat abstractions, implement 1000 lines when 100 would do | **Simplicity First** |
| Models change or remove code they don't understand as side effects, orthogonal to the task | **Surgical Changes** |
| Models lack goal clarity — "make it work" is not a success criterion | **Goal-Driven Execution** |

Source: [forrestchang/andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills)

These four principles form the `## Behavioral Guidelines` section of every
`CLAUDE.md`. They are treated as upstream-locked: the text is copied verbatim
from the source repo and must not be paraphrased, split, or reordered.

---

## 3. Anatomy of a Well-Configured CLAUDE.md

Every `CLAUDE.md` in this pattern has exactly ten top-level sections, in this
order:

```
1.  Title + one-line purpose
2.  ## Project Overview
3.  ## Read First
4.  ## Critical Technical Patterns
5.  ## Debugging
6.  ## Development Workflow
7.  ## Key File Locations
8.  ## Behavioral Guidelines      ← upstream-verbatim; do not edit body text
9.  ## Maintenance Obligations    ← four numbered subsections
10. ## Recurring Problems
```

Do not add sections outside this list. Do not reorder them. Project-specific
content that does not fit any of these sections almost certainly belongs in the
architecture doc, not here.

---

## 4. Section-by-Section Rules

### 4.1 Title + One-Line Purpose

**Rule:** The file title is always `# CLAUDE.md`. The first body line is a single
sentence stating what AI tools should use this file for. It is not a project
description.

> Worked example — this repository's `CLAUDE.md`:
>
> ```
> # CLAUDE.md
>
> Guidance for Claude Code when working in this repository.
> ```

Keep it to one sentence. The project description lives in `## Project Overview`.

---

### 4.2 Project Overview

**Rule:** One short paragraph describing what the system does, followed by a
technology table. The paragraph is written for an AI that has never seen the
repo — it must make the domain and runtime clear in five lines or fewer.

> Worked example — this repository's `CLAUDE.md`:
>
> ```
> A multi-agent software development orchestrator. Users submit tasks via a
> Next.js UI. A Planner AI decomposes them into a DAG of specialist agent Jobs
> stored in Postgres. A polling scheduler executes ready jobs in parallel, calls
> the appropriate LLM, and streams tokens to the browser via SSE.
>
> | Layer | Technology |
> |---|---|
> | Frontend | Next.js 16, TypeScript, Tailwind CSS, shadcn/ui |
> | Backend  | FastAPI, Python 3.12, SQLModel, asyncpg         |
> | Database | PostgreSQL 16, Alembic migrations               |
> ```

The table columns are always `Layer` and `Technology`. One row per major layer.
Do not include version numbers for libraries — only for runtime environments
and frameworks the AI needs to generate compatible code for.

---

### 4.3 Read First

**Rule:** A single bolded pointer to the authoritative architecture reference.
This section exists so the AI reads the right source-of-truth before touching
code, not after making a mistake.

> Worked example — this repository's `CLAUDE.md`:
>
> ```
> ## Read First
>
> **`AGENTS.md`** in the repo root is the authoritative architecture reference.
> Read it before touching the backend. It documents every module, the full data
> model, the run execution flow, all SSE event types, key architectural
> decisions, and known gotchas.
> ```

State exactly which file, where it lives, and a three-to-five word summary of
what it covers. In a repo without an `AGENTS.md`, point to the equivalent
(`docs/architecture.md`, `CONTRIBUTING.md`, etc.).

---

### 4.4 Critical Technical Patterns

**Rule:** A named subsection per pattern. Each subsection follows an identical
two-part shape: (1) what the constraint is and why it exists, (2) the exact
anti-pattern to avoid. Patterns are concrete and tied to a named file or
command.

> Worked example — this repository's `CLAUDE.md`:
>
> ```
> ### Datetime must be timezone-naive
> Postgres `TIMESTAMP WITHOUT TIME ZONE` columns reject timezone-aware datetimes
> from asyncpg. Use the `_now()` helper in `models.py` — it calls
> `.replace(tzinfo=None)`. Never pass `datetime.now(timezone.utc)` directly to
> a model field.
> ```

The pattern: one-sentence "what" → one-sentence "why" → named helper or
command → named anti-pattern. A reader can follow this shape for any stack.

**What belongs here:** constraints that, if violated, cause a non-obvious
runtime failure. The test: would an experienced engineer who has never seen this
codebase make this mistake? If yes, document it here.

**What does not belong here:** general best practices, style preferences,
patterns that are already obvious from the technology table, or information
that belongs in the architecture doc (e.g. data model field descriptions, SSE
event type payloads).

This repository's `CLAUDE.md` currently documents seven patterns in this
section:

- LLM model naming and prefix-based provider routing
- Alembic migrations — always use `DATABASE_URL`, never `alembic.ini`
- Docker volume mount wipes `/app`
- Changes to `packages/` do not hot-reload
- Datetime must be timezone-naive
- `agents_dir` is relative to `/app`
- New API keys require a container recreate

Each is a constraint that has caused a real failure. None are style opinions.

---

### 4.5 Debugging

**Rule:** Tell the AI where to look first. One short paragraph plus a two-column
table: `What` | `Where`. The paragraph gives the priority ordering
("read logs before inspecting code").

> Worked example — this repository's `CLAUDE.md`:
>
> ```
> When the user asks you to examine logs to diagnose an issue, **read log files
> in `logs/` first** before inspecting code or querying the DB. Key log locations:
>
> | What                        | Where                              |
> |-----------------------------|------------------------------------|
> | Planner raw + parsed output | `logs/planner-logs/<run_id>.json`  |
> | Live dispatcher output      | `docker compose logs -f dispatcher`|
> ```

Keep this section to five lines or fewer. It is a quick-reference pointer, not
a debugging tutorial.

---

### 4.6 Development Workflow

**Rule:** A fenced `bash` block with the minimum set of commands needed to
start, migrate, develop, and rebuild. One comment per command explaining what
it does.

> Worked example — this repository's `CLAUDE.md`:
>
> ```bash
> # Start the full stack
> docker compose up -d
>
> # Backend only (hot reload via volume mount)
> docker compose up -d dispatcher
>
> # Run database migrations
> make migrate
>
> # Frontend dev server
> cd apps/frontend && npm run dev
>
> # Rebuild after Dockerfile changes
> docker compose up -d --build dispatcher
> ```

Do not include commands the AI never needs to run autonomously (e.g.
deployment commands, CI/CD triggers). The test: every command in this section
should be one the AI might reasonably invoke while completing a task.

---

### 4.7 Key File Locations

**Rule:** A two-column table: `What` | `Where`. One row per major entry point
or module boundary. Paths are relative to the repo root.

> Worked example — this repository's `CLAUDE.md`:
>
> ```
> | What                          | Where                                      |
> |-------------------------------|--------------------------------------------|
> | FastAPI app entry             | `apps/dispatcher/app/main.py`              |
> | Job executor + LLM routing    | `apps/dispatcher/app/dispatcher.py`        |
> | Scheduler loop                | `apps/dispatcher/app/scheduler.py`         |
> | Agent system prompts          | `packages/agents/*.md`                     |
> | Prompt builder                | `packages/prompts/prompt_builder.py`       |
> | Frontend API client           | `apps/frontend/src/lib/api.ts`             |
> ```

Aim for 8–12 rows. More than 15 rows means the table has become an index —
that belongs in the architecture doc. The test: every row should be a file an
AI would need to find in the first ten minutes of working in this repo.

---

### 4.8 Behavioral Guidelines

**Rule:** This section is upstream-verbatim. Copy the four principles exactly
from [forrestchang/andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills)
and prefix with an attribution block. Do not paraphrase, reorder, or split the
principles. Do not add a fifth principle here — project-specific behavioral
rules belong in other sections.

The section must open with:

```
## Behavioral Guidelines

> Adapted from Andrej Karpathy's observations on LLM coding pitfalls.
> Source: https://github.com/forrestchang/andrej-karpathy-skills

**Tradeoff:** These guidelines bias toward caution over speed. For trivial
tasks, use judgment.
```

Followed by the four principles verbatim (see §5 of this document for the
canonical text of each principle).

The section must close with:

```
**These guidelines are working if:** fewer unnecessary changes in diffs, fewer
rewrites due to overcomplication, and clarifying questions come before
implementation rather than after mistakes.
```

**Why upstream-verbatim?** The four principles are a coherent, tested set.
Paraphrasing degrades precision. Keeping them verbatim also makes it easy to
re-sync when the upstream repo is updated.

---

### 4.9 Maintenance Obligations

**Rule:** Four numbered subsections specifying what the AI must update before
declaring any task done. This section converts the behavioral principle
"Goal-Driven Execution" into a concrete post-task checklist for this repo.

The four subsections are always:

1. **Update README.md** — list the change types that trigger a README update.
2. **Update AGENTS.md** (or equivalent architecture doc) — list the change
   types that trigger an architecture doc update.
3. **Record recurring problems** — instruction to add an entry to the
   `## Recurring Problems` section when a task surfaces a repeatable failure
   mode.
4. **Verify required project files** — confirm that the standard set of project
   documentation files exists and is current. See §11 for the complete list.

> Worked example — this repository's `CLAUDE.md` (subsection 1):
>
> ```
> ### 1. Update README.md
> Review `README.md` and update it if the task changed any of:
> - Visible behavior, new features, or removed features
> - Monorepo structure (new files, directories, or packages)
> - API endpoints, request/response shapes, or query parameters
> - Agent roles, default models, or responsibilities
> - Environment variables or configuration options
> - Log tags or log file locations
> - Make targets or development workflow commands
> ```

Adapt the bullet lists to the actual structure of your repo. The three-subsection
shape is fixed; the bullets inside each are project-specific.

---

### 4.10 Recurring Problems

**Rule:** A numbered list. Each entry has three sub-bullets: **Symptoms**,
**Root cause**, **Fix/check**. Entries are added by the AI during tasks (per
the Maintenance Obligations rule), not by hand during setup.

> Worked example — this repository's `CLAUDE.md`:
>
> ```
> 1. **Planner output truncated → `planner_review` SSE never sent**
>    - **Symptoms:** Frontend stays frozen after clicking Plan; no `[REVIEW]`
>      log line; job output is `{"type": "raw", ...}` instead of
>      `{"type": "subtask_list", ...}`.
>    - **Root cause:** `max_tokens` cap too low for large planner outputs
>      (5–10 subtasks × ~500 tokens each).
>    - **Fix/check:** See `logs/planner-logs/<run_id>.json` for raw output.
>      `LARGE_OUTPUT_ROLES` in `dispatcher.py` sets 8192 for planner/pm/
>      solution_designer/database_architect.
> ```

At setup time this section is empty except for the header and a one-line
description of what the list is for. It grows over time as the AI and team
discover repeatable failure modes.

---

## 5. The Four Principles, In Depth

### 5.1 Think Before Coding

**Karpathy's observation:**
> "The models make wrong assumptions on your behalf and just run along with them
> without checking. They don't manage their confusion, don't seek clarifications,
> don't surface inconsistencies, don't present tradeoffs, don't push back when
> they should."

**The principle (verbatim from upstream):**

```
### 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them — don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.
```

**What this looks like in practice:**

- The AI is asked to "add a retry mechanism to the job executor." Two reasonable
  interpretations exist: retry at the scheduler level (re-queue the job) or
  retry at the LLM call level (re-call the same provider). A compliant AI states
  both, explains the tradeoff, and asks which is intended — rather than picking
  one and implementing it.

- In this repo, a concrete instance of the failure this principle prevents: the
  `_user_stop_requested` set in `dispatcher.py` was added specifically because
  two different `CancelledError` paths (user stop vs. container shutdown) looked
  identical. An AI that assumed they could be handled the same way would produce
  a subtle bug. Surfacing the ambiguity first is the correct behavior.

---

### 5.2 Simplicity First

**Karpathy's observation:**
> "They really like to overcomplicate code and APIs, bloat abstractions, don't
> clean up dead code... implement a bloated construction over 1000 lines when
> 100 would do."

**The principle (verbatim from upstream):**

```
### 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes,
simplify.
```

**What this looks like in practice:**

- Asked to add a per-model token warning, an AI should write a single guard in
  `dispatcher.py` — not a new `TokenWarningManager` class with pluggable
  strategies. The feature is one `if` statement.

- The test to apply: every abstraction must be used in more than one place to
  justify existing. Single-use abstractions are always complexity debt.

---

### 5.3 Surgical Changes

**Karpathy's observation:**
> "They still sometimes change/remove comments and code they don't sufficiently
> understand as side effects, even if orthogonal to the task."

**The principle (verbatim from upstream):**

```
### 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it — don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.
```

**What this looks like in practice:**

- An AI adding a new API route should not reformat the adjacent route files,
  rename variables it finds unclear, or remove imports it suspects are unused.
  Only the new route file and any directly required changes to `main.py` are
  in scope.

- The diff test: open the PR diff. Every changed line should have a clear
  reason traceable to the task description. If a line changed and you cannot
  explain why, it is an orthogonal change and should be reverted.

---

### 5.4 Goal-Driven Execution

**Karpathy's observation:**
> "LLMs are exceptionally good at looping until they meet specific goals...
> Don't tell it what to do, give it success criteria and watch it go."

**The principle (verbatim from upstream):**

```
### 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug"    → "Write a test that reproduces it, then make it pass"
- "Refactor X"     → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]

Strong success criteria let you loop independently. Weak criteria ("make it
work") require constant clarification.
```

**What this looks like in practice:**

- "Fix the checkpoint SSE not being sent" is a weak success criterion.
  "Write an integration test that asserts a `checkpoint_required` SSE event is
  received when a reviewer job returns `request_changes` with `revision_count=1`,
  then make it pass" is a strong one. The AI can loop on the second formulation
  without further input.

- The `## Maintenance Obligations` section in `CLAUDE.md` is a direct
  application of this principle at the file level: it converts the open-ended
  task "keep docs up to date" into three concrete verifiable checks the AI
  applies after every task.

---

## 6. CLAUDE.md vs. Architecture Doc — What Goes Where

| Information type | CLAUDE.md | Architecture doc (AGENTS.md) |
|---|---|---|
| Behavioral rules (the four principles) | Yes | Yes — intentional duplication |
| Project overview + tech table | Yes | Yes |
| Key file locations table | Yes | Yes |
| Development workflow commands | Yes | No |
| Debugging — where to look first | Yes | No |
| Recurring problems log | Yes | No |
| Critical patterns (short, named constraints) | Yes | Yes (some overlap is acceptable) |
| Architecture decisions + rationale | No | Yes |
| Data model field-by-field description | No | Yes |
| SSE event types and payloads | No | Yes |
| Run execution flow (step-by-step) | No | Yes |
| Numbered gotchas list | No | Yes |
| Module responsibilities | No | Yes |
| Config settings table | No | Yes |
| Agent role descriptions | No | Yes |

**The rule of thumb:** if the information would help an AI avoid a concrete
mistake in the next ten minutes, it belongs in `CLAUDE.md`. If it would help
an AI understand the system's design, it belongs in the architecture doc.

Duplication between the two files is acceptable and expected for the four
behavioral principles and the file locations table. Keep both copies in sync.

---

## 7. Maintenance Rules

### When to edit CLAUDE.md

- A critical technical pattern changes (e.g. a new env var is now required at
  container start; a migration command changes).
- A recurring problem is discovered or resolved.
- A debugging location changes (log path renamed, new log file added).
- The development workflow changes (new `make` target, changed port, new
  service added to `docker compose`).
- The four principles are updated upstream — re-sync the
  `## Behavioral Guidelines` section verbatim from
  `forrestchang/andrej-karpathy-skills`.

### When NOT to edit CLAUDE.md

- A new module or service is added — that goes in the architecture doc.
- A new gotcha is identified — that goes in the architecture doc's numbered
  gotchas list.
- A new agent role is added — that goes in the architecture doc.
- A data model field changes — that goes in the architecture doc.
- You want to add a fifth behavioral principle — the four are the complete set
  from the upstream source. Project-specific behavioral notes belong in other
  named sections, not as a fifth principle.

### The upstream-lock rule

The `## Behavioral Guidelines` section body text must remain byte-identical to
the upstream source. The only permitted edits to this section are:

1. Adding or updating the attribution block at the top (the `> Adapted from...`
   and `> Source:` lines).
2. Re-syncing the body text when the upstream repo publishes an update.

Never paraphrase, annotate inline, split across files, or reorder the four
principles.

---

## 8. Anti-Patterns

**Do not paste API contracts into CLAUDE.md.** Endpoint request/response
shapes, query parameter lists, and JSON schemas belong in the architecture doc
or a dedicated API reference. `CLAUDE.md` is not an API reference.

**Do not add a fifth behavioral principle.** The four-principle set is coherent
and upstream-maintained. Adding a fifth principle here breaks the upstream-lock
rule and creates drift. If you have a project-specific behavioral rule, express
it as a concrete obligation in `## Maintenance Obligations` or as a named
pattern in `## Critical Technical Patterns`.

**Do not replace the principles with a link.** `CLAUDE.md` must be
self-contained. AI tools that operate without network access (offline
environments, airgapped CI) or that do not follow external links mid-session
will silently lose the behavioral rules if you replace the text with a URL.

**Do not use CLAUDE.md as a project changelog.** Do not add dated entries,
version numbers, or "as of v2.3" annotations. `CLAUDE.md` is a rules file, not
a history file.

**Do not add subdirectory CLAUDE.md files that duplicate the root.** If a
subdirectory needs AI tooling context (e.g. a frontend sub-package), the
subdirectory `CLAUDE.md` should contain a single-line include pointing to the
shared architecture doc:

```
@AGENTS.md
```

This is the pattern used in `apps/frontend/CLAUDE.md` in this repository. It
ensures tools reading the subdirectory file pick up the shared rules without
creating a second copy that can drift.

**Do not put CLAUDE.md-style rules inside AGENTS.md comment blocks.** The two
files serve different audiences. Mixing them makes neither file reliable as a
quick reference.

---

## 9. Pre-Commit Verification Checklist

Run these five checks before committing any change to `CLAUDE.md`:

1. **Section order** — the ten top-level sections are present and in the order
   defined in §3 of this document.

2. **Principles are upstream-verbatim** — open
   `https://raw.githubusercontent.com/forrestchang/andrej-karpathy-skills/main/CLAUDE.md`
   and confirm the body text of the four principles in your file is
   character-identical. Check em-dashes (`—`) are em-dashes, not ASCII hyphens.

3. **Attribution block is present** — the `## Behavioral Guidelines` section
   opens with the two `>` attribution lines before `**Tradeoff:**`.

4. **File locations table is accurate** — open each path listed in
   `## Key File Locations` and confirm the file exists at that path.

5. **No content outside the ten sections** — there are no headings at the
   `##` level that are not in the list defined in §3. Project-specific
   additions appear inside existing sections as named subsections (`###`),
   not as new top-level sections.

---

## 10. Appendix: Minimal Starter Template

A blank `CLAUDE.md` with all ten sections scaffolded. The
`## Behavioral Guidelines` section is the only pre-filled section — it is
copied verbatim from the upstream source and must not be modified.

Replace every `<TODO>` with project-specific content before use.

```markdown
# CLAUDE.md

<TODO: one sentence — what AI tools should use this file for>

## Project Overview

<TODO: one paragraph describing what the system does>

| Layer | Technology |
|---|---|
| <TODO> | <TODO> |

## Read First

**`<TODO: filename>`** <TODO: one sentence — what it covers and why to read it first>

## Critical Technical Patterns

### <TODO: pattern name>
<TODO: what the constraint is and why. Named anti-pattern on last line.>

## Debugging

<TODO: one sentence — priority ordering for investigation>

| What | Where |
|---|---|
| <TODO> | <TODO> |

## Development Workflow

```bash
# <TODO: comment>
<TODO: command>
```

## Key File Locations

| What | Where |
|---|---|
| <TODO> | <TODO> |

---

## Behavioral Guidelines

> Adapted from Andrej Karpathy's observations on LLM coding pitfalls.
> Source: https://github.com/forrestchang/andrej-karpathy-skills

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

### 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them — don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it — don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

### 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

---

## Maintenance Obligations

After every development task, apply the following checks before declaring work done:

### 1. Update README.md
Review `README.md` and update it if the task changed any of:
- <TODO: list change types relevant to your repo>

### 2. Update <TODO: architecture doc filename>
Review `<TODO>` and update it if the task changed any of:
- <TODO: list change types relevant to your repo>

### 3. Record recurring problems
If the task **surfaced** or **resolved** a problem that could recur in the future, add an entry to `## Recurring Problems` below. Be specific: what triggered it, how it manifested, and what to check first.

### 4. Verify required project files
Before closing any task, confirm these files exist and reflect the current state of the project:
- `CONTRIBUTING.md` — update if the dev workflow, test commands, or setup steps changed
- `CHANGELOG.md` — add an entry under `## [Unreleased]` for every user-visible change
- `ARCHITECTURE.md` — update if service boundaries, data flow, or top-level entities changed
- `docs/adr/` — add a new ADR file if a significant architectural decision was made
- `.github/workflows/ci.yml` — update if new test suites, build steps, or required services were added

These files must also be created when starting a new project before any development begins. See §11 for detailed requirements for each file type.

---

## Recurring Problems

A living record of problems that have recurred or are likely to recur. Check this list when diagnosing unexpected behaviour before diving into code.

<!-- Entries are added here by the AI during tasks, not during setup. -->
```

---

## 11. Required Project Files

Every project — regardless of size — must have the following files present before development begins. These files must be created at project start and kept current after each development step (per §4.9 subsection 4).

### 11.1 `README.md`
What the project does, the technology stack, quick-start instructions, environment variables, and basic commands. The audience is a developer who has never seen the project. The ten-minute test: can a new engineer clone the repo, run it, and understand what they're looking at, using only this file?

### 11.2 `CONTRIBUTING.md`
How to contribute: prerequisites, local setup, branch naming, commit message conventions, how to run tests, how to lint/format, migration workflow, PR process, and how to add new features (agents, providers, migrations). Keeps contribution knowledge out of heads and in the repo.

### 11.3 `CHANGELOG.md`
Release notes following [Keep a Changelog](https://keepachangelog.com) format. Always has an `## [Unreleased]` section at the top. The AI adds an entry here for every user-visible change as part of the Maintenance Obligations check. Do not use `CLAUDE.md` as a changelog (see §8 anti-patterns).

### 11.4 `ARCHITECTURE.md`
A high-level architecture overview: service diagram, service boundaries, request lifecycle, data model summary, and an index of ADRs. Not a substitute for the authoritative architecture doc (`AGENTS.md`) — it is a fast orientation layer that links to the full detail.

### 11.5 `docs/adr/` — Architecture Decision Records
One file per significant architectural decision. Format: title, status (Accepted/Deprecated/Superseded), date, context, decision, consequences. Add a new ADR whenever a decision is made that would be surprising or non-obvious to a future engineer. Index them from `ARCHITECTURE.md`. Use [MADR format](https://adr.github.io/madr/) or equivalent.

### 11.6 `CLAUDE.md` (and equivalent AI guidance files)
Already covered by this document. Required in every project. See §1–§10 for rules.

### 11.7 `docker-compose.yml`, `Dockerfile`, `Makefile`
Local development environment definition. `docker compose up -d` must start the full stack in a single command. `Makefile` provides shorthand targets for common operations (migrate, test, logs). If Docker is not used, an equivalent single-command setup (e.g. `npm run dev`, `devcontainer`) must be present.

### 11.8 Language-native dependency file (`pyproject.toml`, `package.json`, etc.)
The project's dependency manifest with scripts, test/lint/build commands, and entry points. Must include a test command and a lint command.

### 11.9 `.env.example`
All environment variables the project needs, with placeholder values and a one-line comment per variable explaining what it is and where to get it. Never commit `.env` with real values. `.env.example` is the canonical source of truth for what configuration is required.

### 11.10 `.github/workflows/ci.yml` (or equivalent CI config)
CI pipeline that runs on every push and pull request. Must run the test suite(s) and block merge on failure. Optionally: lint, type check, build. If the project is not on GitHub, adapt to `.gitlab-ci.yml`, `azure-pipelines.yml`, etc.

---

### What "created at project start" means

When starting a new project (or onboarding an existing project):
1. Create all 10 file types before writing any feature code.
2. Stubs are acceptable for CHANGELOG and ADRs at day zero.
3. The CI pipeline should pass (even if it runs zero tests initially).
4. After each development step, update the relevant files per §4.9 subsection 4.

The goal is that any engineer — human or AI — can orient themselves in under ten minutes using only these files.
