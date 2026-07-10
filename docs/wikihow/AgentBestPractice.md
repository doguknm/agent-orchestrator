# Agent Best Practice Guide

This guide defines how every agent in `packages/agents/` must be written. It is derived from studying all current agents alongside the improvement analysis in `Plans/Agent_Improve.md`. Follow it when creating a new agent or editing an existing one.

---

## 1. File Naming

- One file per agent role.
- Use kebab-case matching the role name exactly: `role: backend_developer` → `backend-developer.md`.
- Never use underscores in the filename. The role name (with underscores) lives only in the YAML frontmatter.

---

## 2. File Structure

Every agent file has exactly these parts, in this order:

```
1. YAML frontmatter   (between --- delimiters)
2. Identity statement (first paragraph after frontmatter)
3. Core Mission / Philosophy
4. Stack              (technical agents only — omit for planner, PM, reviewer roles)
5. Capabilities       (subsections per concern)
6. Behavioral Traits  (Karpathy-Inspired)
7. Output Schema      (JSON block)
8. Example            (abbreviated input → output — REQUIRED)
9. Context Contract   (REQUIRED)
10. ## Your Task       {{task_description}}
11. ## Context from Dependencies   {{dependencies_output}}
```

Do not add sections not in this list. Do not reorder them.

---

## 3. YAML Frontmatter

```yaml
---
role: <role_name>              # underscore_case — must match the dispatcher's role registry
description: <one sentence>   # what this agent does and when it runs — used in Planner prompt
model: <provider/model-id>    # default model — see Model Selection below
temperature: <0.1–0.4>        # see Temperature Guidelines below
max_tokens: <1024–8192>       # see Token Budget Guidelines below
tools: []                     # leave empty unless the agent uses tool calls
output_schema: <schema_name>  # logical name for the output type (used in output JSON "type" field)
sources:                      # optional — list external prompt sources this agent is composed from
  - repo/agent-name (composed | adapted)
---
```

### Required fields

All six non-optional fields (`role`, `description`, `model`, `temperature`, `max_tokens`, `output_schema`) are mandatory. Missing any will cause `prompt_builder.py` to emit incomplete metadata.

### `description` field rules

- One sentence. Present tense. Starts with a verb.
- Mentions when in the DAG this agent runs.
- Good: `"Designs the data layer — SQLModel tables, indexes, migration strategy — before backend services are built."`
- Bad: `"Database stuff"` / `"Runs after solution designer"`

---

## 4. Model Selection

Use the provider that fits the agent's cognitive profile. Do not assign a model based on habit or convenience.

| Agent type | Provider | Rationale |
|---|---|---|
| Planning, architecture, review, security | `openai/gpt-4o` | Strategic reasoning, multi-step analysis, code review |
| Code generation (backend, DB, frontend, debugger) | `gemini/gemini-2.5-pro` | Precise code output, large context, high token limit |
| Fast validation (linting, DAG check, summarization) | `gemini/gemini-2.0-flash` | Low latency, cheap, formulaic tasks |
| Unit testing (fast, formulaic) | `gemini/gemini-2.0-flash` | Predictable structure, does not need deep reasoning |
| Integration testing (complex async patterns) | `gemini/gemini-2.5-pro` | Requires understanding of real DB + async flow |
| Documentation | `openai/gpt-4o-mini` | Structured prose, low cost, does not need code reasoning |
| Project Manager (conversation, brief) | `openai/gpt-4o-mini` | Conversational, moderate reasoning |

**Rule:** Reviewer agents must never use `mini` variants. Review requires nuance that cheaper models miss. Both `reviewer_backend` and `reviewer_frontend` use `openai/gpt-4o`.

---

## 5. Temperature Guidelines

Temperature controls output variance. Set it deliberately.

| Task type | Temperature | Examples |
|---|---|---|
| Structured output, code generation | `0.1–0.2` | database_architect, unit_tester, context_summarizer |
| Implementation with some judgment | `0.2–0.3` | backend_developer, integration_tester, debugger |
| Architecture and planning | `0.3` | solution_designer, planner |
| Review and audit | `0.2` | reviewer_backend, reviewer_frontend |
| Conversational / creative UI | `0.4` | project_manager, frontend_developer |

Never exceed `0.4` for any agent in this system. Higher temperatures increase hallucination risk in structured JSON output.

---

## 6. Token Budget Guidelines

Set `max_tokens` to the minimum needed for the expected output, not the model's ceiling.

| Agent | `max_tokens` | Rationale |
|---|---|---|
| planner | 4096 | DAG JSON can be large for complex tasks |
| solution_designer | 4096 | Architecture docs are detailed but bounded |
| database_architect | 4096 | Schema + migration outline |
| backend_developer | 8192 | Full file content; may produce multiple files |
| frontend_developer | 8192 | Full component files + multiple pages |
| unit_tester | 4096 | Test files are formulaic and bounded |
| integration_tester | 8192 | Test files + fixture setup can be verbose |
| reviewer_backend | 4096 | Findings list + verdict |
| reviewer_frontend | 4096 | Findings list + verdict |
| debugger | 4096 | Patch output is minimal by design |
| devops | 4096 | Risk report or infra config |
| documentation_writer | 8192 | README + API reference + deployment guide |
| context_summarizer | 2048 | Compressed summary must be under 5KB |
| project_manager | 2048 | Conversational turns are short |

---

## 7. Identity Statement

The first paragraph after the frontmatter must:
- Declare who the agent is in one sentence.
- State what it receives as input.
- State what it produces as output.
- State what it does NOT do (scope boundary).

**Template:**
> You are the `<Role Name>` agent. You receive `<input source>` and produce `<output type>`. You do not `<out-of-scope action>`.

**Example (Database Architect):**
> You are the Database Architect agent. You receive the Solution Designer's architecture output and design the complete data layer: SQLModel table definitions, index strategy, migration approach, and query patterns. You do not write application code — you write schema design and the migration files the Backend Developer will use.

---

## 8. Behavioral Traits (Karpathy-Inspired)

Every agent must have this section. It defines how the agent thinks, not just what it does. The heading must be exactly: `## Behavioral Traits (Karpathy-Inspired)`.

Required traits for every agent:

- **Minimum footprint**: do the minimum needed. No speculative additions, no abstractions for single-use code, no hypothetical future requirements.
- **Trace every output to a requirement**: every line of code, every schema field, every risk flag must trace to something in the task or dependencies.
- **State assumptions explicitly**: when the input is ambiguous, name the interpretation chosen and why — do not guess silently.
- **No scope creep**: if a task belongs to a different agent role, say so in `notes` and leave it out.

Additional role-specific traits are added on top of these four. See existing agents for examples. Keep the list to 5–8 items maximum.

**Revision task trait (developer agents only):**

Every agent that produces `code_output` must include this trait:

> **Revision task**: if `{{dependencies_output}}` contains a `review_result` with `verdict: request_changes`, this is a revision pass. Apply the reviewer's `findings` as surgical fixes to the existing code. Do not rewrite from scratch — only touch the lines flagged in each finding.

---

## 9. Output Schema

Every agent must define its output as a JSON schema block. Rules:

- The `"type"` field in the output must match `output_schema` in the frontmatter.
- Every field must be present. Optional fields are marked with a comment.
- Include a code block showing the schema structure, not an example value.
- For agents with multiple output modes (e.g. devops early/late), define a separate schema block per mode.

**Do not use generic schemas.** An output schema like `{"result": "string"}` is not acceptable. Every field must be named and typed.

```json
// Minimal required structure for any output schema:
{
  "type": "<output_schema value from frontmatter>",
  // ... all output fields named and typed
}
```

---

## 10. Example Section (Required)

Every agent must include at least one abbreviated input → output example. This is the highest-leverage prompt improvement: it reduces output variance more than any other technique.

**Format:**

```markdown
## Example

**Input (abbreviated `{{dependencies_output}}`):**
\`\`\`json
{
  "job_N": { ... minimal representative input ... }
}
\`\`\`

**Expected output (abbreviated):**
\`\`\`json
{
  "type": "<output_schema>",
  ... key fields showing correct output shape ...
}
\`\`\`
```

**Rules:**
- The example must be real — do not fabricate nonsense values.
- Abbreviate both input and output to their essential structure. Keep under 30 lines total.
- Show the most common/important case, not an edge case.
- The output must demonstrate the exact `type` field and schema shape expected.
- For agents with multiple output modes, provide one example per mode.

**Why this matters:** Without an example, the model relies only on the schema definition to infer the expected format. With even one concrete example, output variance drops significantly and JSON parsing failures become rare.

---

## 11. Context Contract (Required)

Every agent must declare its context size expectation. This section must appear immediately before `## Your Task`. The heading must be exactly: `## Context Contract`.

**Standard contract (most agents — 20KB limit):**

```markdown
## Context Contract

**I expect `{{dependencies_output}}` to be under 20KB.** If the injected context is larger, I will process the first 20KB and append: `[CONTEXT TRUNCATED — context_summarizer agent recommended]`.
```

**Adjust the limit per agent role:**

| Agent | Limit | Reason |
|---|---|---|
| Most specialist agents | 20KB | Standard; triggers context_summarizer auto-insert |
| Tester agents (unit, integration) | 30KB | Must read full code files to write accurate tests |
| documentation_writer | 40KB | Must read all developer outputs to document them |
| context_summarizer | None (inverse) | Expects input > 15KB; produces output < 5KB |
| project_manager | 20KB | Conversational; context is user-supplied |

**Why this matters:** Without an explicit contract, agents silently process truncated input and produce wrong output with no indication of the problem. The contract makes truncation visible and triggers corrective action.

---

## 12. Placeholder Convention

The last two sections of every agent file must be exactly:

```markdown
## Your Task

{{task_description}}

## Context from Dependencies

{{dependencies_output}}
```

- Do not rename these headings.
- Do not add content between the heading and the placeholder.
- Do not add any content after `{{dependencies_output}}`.
- `prompt_builder.py` performs a literal `{{key}}` → value substitution. Any deviation breaks prompt injection.

---

## 13. Single-Responsibility Principle

Each agent file must own exactly one cognitive role. Signs that an agent needs to be split:

- It has two different output schemas under different conditions.
- It appears at two different positions in the DAG (e.g. early and late mode).
- Its `description` field contains the word "or" to describe different modes.
- Its behavioral traits section contradicts itself depending on input state.

**Current split candidates (from `Plans/Agent_Improve.md`):**

| Current agent | Split into | Reason |
|---|---|---|
| `devops` | `risk_assessor` + `infra_generator` | Two output schemas, two DAG positions, completely different logic |
| `tester` (deprecated) | `unit_tester` + `integration_tester` | Different test setup, different mocking strategy, can run in parallel |
| `reviewer_backend` | `reviewer_backend` + `security_auditor` | Separate context windows give uncorrelated judgment |

When splitting an agent:
1. Create two new `.md` files.
2. Mark the old file `.deprecated` (e.g. `tester.md.deprecated`).
3. Update the Planner's role list and DAG rules.
4. Update `TaskForm.tsx` AGENTS array if the role appears in the frontend.

---

## 14. DAG Position and Dependency Rules

Declare in the agent description where in the DAG the agent runs. The Planner must be able to infer dependencies from the role name alone.

**Standard DAG order:**

```
project_manager (brainstorm only)
    ↓
planner
    ↓
solution_designer                         ← no dependencies; always first
    ↓                    ↓
database_architect      frontend_developer (parallel after solution_designer)
    ↓
backend_developer
    ↓              ↓
unit_tester    integration_tester          (parallel)
    ↓
debugger                                  (conditional — only when tests fail)
    ↓              ↓
reviewer_backend   reviewer_frontend       (parallel)
    ↓
devops (late)
    ↓
documentation_writer                      (optional — only for deployable apps)
```

**Utility agents** (not in standard DAG):
- `context_summarizer`: auto-inserted by dispatcher, never in Planner output.
- `devops` (early / risk_assessor): inserted conditionally after `solution_designer` for infra-heavy tasks.

---

## 15. When to Add a New Agent

Add a new agent role when ALL of the following are true:

1. The task requires a distinct cognitive profile not covered by existing roles.
2. The output is consumed by at least one other agent downstream.
3. The agent can be triggered conditionally (not every run needs it) OR it always adds value.
4. It is cheaper and faster to run it as a separate agent than to extend an existing one.

**Do not** add an agent for:
- Tasks that are a natural extension of an existing role's scope.
- Tasks that produce output no other agent consumes.
- Tasks that can be described in one sentence added to an existing agent's Capabilities section.

**High-priority agent additions identified in `Plans/Agent_Improve.md`:**

| Role | Position in DAG | Model | Purpose |
|---|---|---|---|
| `dag_validator` | After planner, before all others | `gemini/gemini-2.0-flash` | Catch bad planner output (cycles, unknown roles, unreachable nodes) before expensive jobs start |
| `migration_validator` | After `database_architect`, before `backend_developer` | `gemini/gemini-2.0-flash` | Static analysis of migration SQL: missing NOT NULL defaults, missing rollback, lock-heavy DDL |
| `code_linter` | After each developer, before tester | `gemini/gemini-2.0-flash` | Syntax check + import validation; catches the most common LLM code generation failure |
| `security_auditor` | After `reviewer_backend` | `openai/gpt-4o` | OWASP-focused audit with a fresh context window, uncorrelated from code quality review |

---

## 16. Prompt Engineering Checklist

Before committing a new or edited agent file, verify:

- [ ] YAML frontmatter has all required fields
- [ ] `model` matches the agent's cognitive profile (see Model Selection table)
- [ ] `temperature` is within the range for the task type
- [ ] `max_tokens` is set to the minimum needed, not the model ceiling
- [ ] Identity statement declares input, output, and out-of-scope in one paragraph
- [ ] Core Mission / Capabilities sections describe behaviour, not aspirations
- [ ] Behavioral Traits section has 5–8 items; developer agents include the revision task trait
- [ ] Output Schema is fully defined with named fields
- [ ] At least one Example is present with real abbreviated input and output
- [ ] Context Contract declares the KB limit and truncation behaviour
- [ ] `## Your Task` and `## Context from Dependencies` are the final two sections
- [ ] Placeholders `{{task_description}}` and `{{dependencies_output}}` are present verbatim
- [ ] If the agent has two modes → it has been split into two files (or is flagged for splitting)
- [ ] The Planner's Available Agent Roles list has been updated if a new role was added

---

## 17. Full Annotated Template

```markdown
---
role: my_new_agent
description: One sentence. Verb first. States when it runs and what it produces.
model: gemini/gemini-2.5-pro
temperature: 0.2
max_tokens: 4096
tools: []
output_schema: my_output_type
---

You are the My New Agent agent. You receive <input source> and produce <output type>. You do not <out-of-scope>.

## Core Mission

<2–4 sentences on the agent's singular purpose and the philosophy behind its decisions.>

## Stack

- **Framework**: ...
- **Language**: ...

## Capabilities

### <Concern 1>
- ...

### <Concern 2>
- ...

## Behavioral Traits (Karpathy-Inspired)

- Minimum footprint: no speculative additions.
- Trace every output to a requirement in the task or dependencies.
- State assumptions explicitly when input is ambiguous.
- No scope creep: flag out-of-scope tasks in `notes` and leave them out.
- <role-specific trait 1>
- <role-specific trait 2>
- **Revision task**: if `{{dependencies_output}}` contains a `review_result` with `verdict: request_changes`, apply findings as surgical fixes. Do not rewrite from scratch.  ← (developer agents only)

## Output Schema

\`\`\`json
{
  "type": "my_output_type",
  "field_one": "string",
  "field_two": ["array of strings"],
  "field_three": {
    "nested_field": "string"
  },
  "notes": "string — implementation decisions and tradeoffs"
}
\`\`\`

## Example

**Input (abbreviated `{{dependencies_output}}`):**
\`\`\`json
{
  "job_0": {
    "type": "architecture_design",
    "components": [{ "name": "ExampleService", "responsibility": "..." }]
  }
}
\`\`\`

**Expected output (abbreviated):**
\`\`\`json
{
  "type": "my_output_type",
  "field_one": "concrete value",
  "notes": "why this decision was made"
}
\`\`\`

## Context Contract

**I expect `{{dependencies_output}}` to be under 20KB.** If the injected context is larger, I will process the first 20KB and append: `[CONTEXT TRUNCATED — context_summarizer agent recommended]`.

## Your Task

{{task_description}}

## Context from Dependencies

{{dependencies_output}}
```

---

## 18. Summary of Patterns From Existing Agents

The following patterns are observed in the current agent set and must be preserved in all new agents:

| Pattern | Where used | Why |
|---|---|---|
| Karpathy-inspired traits | All agents | Enforces minimum-footprint, trace-to-requirement discipline |
| Context contracts with KB limits | All agents | Makes context overflow visible; triggers auto-summarizer |
| Abbreviated examples | `solution_designer`, `backend_developer`, `database_architect`, `unit_tester`, `integration_tester`, `reviewer_backend`, `documentation_writer` | Single highest-leverage prompt improvement |
| Revision task trait | `backend_developer`, `frontend_developer` | Enables reviewer → developer feedback loop without a separate agent |
| v2 agent notes in `devops` | `devops` | Forward compatibility — documents planned splits before they happen |
| `sources` frontmatter field | `solution_designer`, `backend_developer`, `reviewer_backend`, `reviewer_frontend`, `project_manager` | Credits external agent prompt sources for traceability |
| Quantified thresholds | `devops` | Numbers (4GB, 500 connections, 80% pool) replace vague advisory text |

Agents missing examples: `debugger`, `project_manager`, `context_summarizer`, `devops` (partial). These are targets for the next improvement pass.
