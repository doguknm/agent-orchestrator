# Agent Creation Guide

This guide explains how to design, configure, and commit a new AI agent. It synthesises patterns from the three example projects in this repository — agentic-flow (ExampleProject1), the four-framework catalog (ExampleProject2/3: CrewAI, AutoGen, Agno, LangGraph) — into a single reference you can follow regardless of framework.

**Relationship to other guides:**
- `wikihow/AgentBestPractice.md` — deep-dive on the agentic-flow `.md` file format (YAML frontmatter, 11-part structure, prompt engineering checklist). If you are writing agents for the agentic-flow system, read that guide first and use this one for the broader context.
- `wikihow/PipelineCreationGuide.md` — how to wire agents you have created into a pipeline.

---

## 1. When to Create a New Agent

Create a new agent role only when **all** of the following are true:

1. The task requires a distinct cognitive profile not covered by any existing role.
2. The output is consumed by at least one other agent or by the end user.
3. The agent can be triggered conditionally, or it always adds measurable value.
4. It is cheaper and faster to run it as a separate agent than to extend an existing one.

**Do not** create an agent for:
- Tasks that are a natural extension of an existing role's scope.
- Tasks whose output no other component consumes.
- Tasks describable in one sentence added to an existing agent's Capabilities section.

**Single-responsibility test:** an agent file that needs the word "or" in its description to cover two different modes is a split candidate, not a single agent.

---

## 2. Generic Agent Configuration Schema

Every agent — regardless of framework — can be described by the same set of conceptual fields. Map these to your framework's syntax in §7.

```
Agent
├── Identity
│   ├── name          – Human-readable identifier
│   ├── role          – Job title / persona (e.g. "Financial Analyst")
│   ├── goal          – Primary objective in one sentence
│   └── backstory     – Context/personality that shapes the agent's tone
│
├── Model Binding
│   ├── provider      – OpenAI / Anthropic / Google / local (Ollama / llama.cpp)
│   ├── model_id      – e.g. gpt-4o, claude-sonnet-4-6, gemini-2.5-pro
│   └── inference_cfg – temperature, max_tokens, top_p, context window
│
├── Capabilities
│   ├── tools         – Functions / APIs the agent may call
│   ├── memory        – Short-term (conversation history) / long-term (vector DB)
│   ├── knowledge     – Static knowledge base (PDFs, docs, embeddings)
│   └── code_exec     – Whether the agent can generate and run code
│
├── Task / Input-Output
│   ├── description   – What the agent must do for this invocation
│   ├── expected_output – Format and content of the result
│   ├── inputs        – Variables injected at runtime
│   └── context       – Output from prior agents passed as input
│
├── Orchestration
│   ├── process       – How agents are chained (sequential / hierarchical / graph)
│   ├── manager       – Optional LLM-based manager that delegates tasks
│   └── human_input   – Points at which a human must approve or provide input
│
└── Guardrails
    ├── max_iter      – Iteration / retry cap
    ├── verbose       – Logging level
    └── output_format – Pydantic model / JSON schema / plain text
```

---

## 3. Naming and File Conventions

| Framework | Convention | Example |
|-----------|-----------|---------|
| agentic-flow | One `.md` file per role; kebab-case matching the role name | `role: backend_developer` → `backend-developer.md` |
| CrewAI | Agent defined in `config/agents.yaml`; key is the agent identifier | `researcher:` in `agents.yaml` |
| AutoGen | Python variable name matches role; class is `AssistantAgent` or `UserProxyAgent` | `assistant = AssistantAgent(name="assistant", ...)` |
| Agno | Python variable name; `Agent(name="Finance Agent", role="...")` | `finance_agent = Agent(name="Finance Agent", ...)` |
| LangGraph | Node name in `StateGraph`; function name matches role | `builder.add_node("planner", planner_node)` |

**Universal rules:**
- One file (or one object) per role. Never pack two distinct roles into a single definition.
- Use underscores in role name identifiers; use kebab-case in filenames (agentic-flow only).
- Never leave the `name` / `role` field blank or generic (`"agent_1"`).

---

## 4. Model Selection

Choose the provider that matches the agent's cognitive demand. Do not assign models by habit.

| Agent type | Recommended model | Rationale |
|------------|------------------|-----------|
| Planning, architecture, review, security | `openai/gpt-4o` | Strategic reasoning, multi-step analysis |
| Code generation (backend, DB, frontend, debugger) | `gemini/gemini-2.5-pro` | Precise code output, large context |
| Fast validation (linting, DAG check, summarisation) | `gemini/gemini-2.0-flash` | Low latency, cheap, formulaic tasks |
| Unit testing | `gemini/gemini-2.0-flash` | Predictable structure; does not need deep reasoning |
| Integration testing | `gemini/gemini-2.5-pro` | Requires understanding of real DB and async flow |
| Documentation | `openai/gpt-4o-mini` | Structured prose, low cost |
| Project manager / conversational | `openai/gpt-4o-mini` | Conversational, moderate reasoning |

**Hard rule:** reviewer agents must never use `mini` variants — review requires nuance that smaller models miss.

For frameworks other than agentic-flow, substitute equivalent models from your chosen provider (e.g. `claude-sonnet-4-6` for complex reasoning, `claude-haiku-4-5` for fast tasks).

---

## 5. Temperature and Token Budget

### Temperature

Controls output variance. Set it deliberately.

| Task type | Temperature | Examples |
|-----------|-------------|---------|
| Structured output, code generation | `0.1–0.2` | database_architect, unit_tester, context_summarizer |
| Implementation with some judgment | `0.2–0.3` | backend_developer, integration_tester, debugger |
| Architecture and planning | `0.3` | solution_designer, planner |
| Review and audit | `0.2` | reviewer_backend, reviewer_frontend |
| Conversational / creative | `0.4` | project_manager, frontend_developer |

Never exceed `0.4`. Higher temperatures increase hallucination risk in structured output.

### Token Budget

Set `max_tokens` to the minimum needed for the expected output, not the model's ceiling.

| Agent role | `max_tokens` | Reason |
|------------|-------------|--------|
| planner | 4096 | DAG JSON can be large for complex tasks |
| solution_designer | 4096 | Architecture docs are detailed but bounded |
| database_architect | 4096 | Schema + migration outline |
| backend_developer | 8192 | Full file content; may produce multiple files |
| frontend_developer | 8192 | Full component files + multiple pages |
| unit_tester | 4096 | Test files are formulaic and bounded |
| integration_tester | 8192 | Test files + fixture setup can be verbose |
| reviewer | 4096 | Findings list + verdict |
| debugger | 4096 | Patch output is minimal by design |
| documentation_writer | 8192 | README + API reference + deployment guide |
| context_summarizer | 2048 | Compressed summary must stay under 5KB |
| project_manager | 2048 | Conversational turns are short |

---

## 6. Identity Statement

The first prose paragraph of every agent definition must:

- Declare who the agent is in one sentence.
- State what it receives as input.
- State what it produces as output.
- State what it does **not** do (scope boundary).

**Template:**
> You are the `<Role Name>` agent. You receive `<input source>` and produce `<output type>`. You do not `<out-of-scope action>`.

**Example (Database Architect):**
> You are the Database Architect agent. You receive the Solution Designer's architecture output and design the complete data layer: SQLModel table definitions, index strategy, migration approach, and query patterns. You do not write application code — you write schema design and the migration files the Backend Developer will use.

In frameworks without a prose identity section (CrewAI YAML, LangGraph node), encode the same content in `role`, `goal`, and `backstory` fields.

---

## 7. Behavioral Traits

Every agent must articulate how it thinks, not just what it does. These four traits are mandatory for every agent regardless of framework:

- **Minimum footprint** — do the minimum needed. No speculative additions, no abstractions for single-use code, no hypothetical future requirements.
- **Trace every output to a requirement** — every line of code, every schema field, every risk flag must trace to something in the task or dependencies.
- **State assumptions explicitly** — when the input is ambiguous, name the interpretation chosen and why. Never guess silently.
- **No scope creep** — if a task belongs to a different agent role, say so and leave it out.

Add role-specific traits on top of these four. Keep the total list to 5–8 items.

**Revision-pass trait (developer agents only):** any agent that produces code output must also include:

> **Revision task**: if the dependencies contain a review result with `verdict: request_changes`, apply the reviewer's findings as surgical fixes. Do not rewrite from scratch — only touch the lines flagged in each finding.

---

## 8. Output Schema

Every agent must declare the exact shape of its output before it runs. Rules:

- Every field must be named and typed. Generic schemas like `{"result": "string"}` are not acceptable.
- For agents with multiple output modes, define a separate schema block per mode.
- The `"type"` field in the output must match the `output_schema` identifier in the agent's frontmatter or configuration.

**Minimal required structure (JSON):**

```json
{
  "type": "<output_schema_name>",
  "field_one": "string",
  "field_two": ["array of strings"],
  "nested": {
    "sub_field": "string"
  },
  "notes": "string — implementation decisions and tradeoffs"
}
```

For non-JSON frameworks: use a Pydantic model (`expected_output` in CrewAI), a typed `TypedDict` return (LangGraph node), or a structured `instructions` list (Agno).

---

## 9. Example Section

Every agent must include at least one abbreviated input → output example. This is the highest-leverage prompt improvement: it reduces output variance more than any other technique.

**Format:**

```
Input (abbreviated):
  {
    "job_0": { ... minimal representative input ... }
  }

Expected output (abbreviated):
  {
    "type": "<output_schema>",
    ... key fields showing correct output shape ...
  }
```

**Rules:**
- Use real values, not placeholder nonsense.
- Abbreviate both input and output to their essential structure. Keep under 30 lines total.
- Show the most common case, not an edge case.
- For agents with multiple output modes, provide one example per mode.

---

## 10. Context Contract

Every agent must declare how much input context it expects and what to do when that limit is exceeded.

**Standard contract (most agents — 20KB):**

> I expect the injected context to be under 20KB. If the injected context is larger, I will process the first 20KB and append: `[CONTEXT TRUNCATED — context_summarizer agent recommended]`.

**Adjust by role:**

| Agent | Limit | Reason |
|-------|-------|--------|
| Most specialist agents | 20KB | Standard; triggers auto-summariser |
| Tester agents (unit, integration) | 30KB | Must read full code files |
| documentation_writer | 40KB | Must read all developer outputs |
| context_summarizer | None (inverse) | Expects input > 15KB; produces output < 5KB |
| project_manager | 20KB | Conversational; context is user-supplied |

Without an explicit contract, agents silently process truncated input and produce wrong output with no indication of the problem.

---

## 11. Framework-Specific Quick Reference

### 11.1 agentic-flow (Markdown + YAML frontmatter)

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

You are the My New Agent agent. You receive <input> and produce <output>. You do not <out-of-scope>.

## Core Mission
...

## Capabilities
...

## Behavioral Traits (Karpathy-Inspired)
- Minimum footprint: ...
- Trace every output to a requirement.
- State assumptions explicitly.
- No scope creep.
- <role-specific trait>

## Output Schema
\`\`\`json
{ "type": "my_output_type", "field": "string" }
\`\`\`

## Example
**Input:** ...
**Output:** ...

## Context Contract
I expect {{dependencies_output}} to be under 20KB. ...

## Your Task
{{task_description}}

## Context from Dependencies
{{dependencies_output}}
```

See `wikihow/AgentBestPractice.md` for the full 17-section annotated template.

---

### 11.2 CrewAI (YAML configuration)

```yaml
# config/agents.yaml
researcher:
  role: "Senior Research Analyst"
  goal: "Uncover cutting-edge developments in {topic}"
  backstory: >
    You are an expert at finding and synthesising information
    from diverse online sources.
  llm: openai/gpt-4o
  tools: [web_search_tool]
  verbose: true
  max_iter: 5
  memory: true
  allow_delegation: false
```

```python
# crew.py
from crewai.project import CrewBase, agent
from crewai import Agent

@CrewBase
class MyCrew:
    agents_config = "config/agents.yaml"

    @agent
    def researcher(self) -> Agent:
        return Agent(config=self.agents_config["researcher"])
```

Key knobs: `process`, `manager_llm`, `memory`, `planning`, `human_input` (on Task).

---

### 11.3 AutoGen (Python objects)

```python
from autogen import AssistantAgent, UserProxyAgent

llm_config = {"model": "gpt-4o", "temperature": 0.2}

assistant = AssistantAgent(
    name="assistant",
    system_message="You are a helpful AI assistant that <identity statement>.",
    llm_config=llm_config,
)

user_proxy = UserProxyAgent(
    name="user_proxy",
    human_input_mode="NEVER",          # ALWAYS | TERMINATE | NEVER
    max_consecutive_auto_reply=10,
    code_execution_config={"work_dir": "coding", "use_docker": False},
    is_termination_msg=lambda x: "TERMINATE" in x.get("content", ""),
)
```

Key knobs: `human_input_mode`, `code_execution_config`, `max_consecutive_auto_reply`, `is_termination_msg`.

---

### 11.4 Agno (Python object)

```python
from agno.agent import Agent
from agno.models.openai import OpenAIChat
from agno.tools.yfinance import YFinanceTools

finance_agent = Agent(
    name="Finance Agent",
    role="Stock market analyst",
    model=OpenAIChat(id="gpt-4o"),
    tools=[YFinanceTools(stock_price=True, analyst_recommendations=True)],
    instructions=["Always use tables to display data.", "Cite your sources."],
    show_tool_calls=True,
    markdown=True,
)
```

Key knobs: `tools`, `knowledge`, `memory`, `storage`, `search_knowledge`, `markdown`.

---

### 11.5 LangGraph (Node function)

```python
from langgraph.graph import StateGraph, END
from typing import TypedDict, Annotated
import operator

class AgentState(TypedDict):
    messages: Annotated[list, operator.add]
    result: str

def my_agent_node(state: AgentState) -> AgentState:
    # call LLM with typed state; return updated state slice
    response = llm.invoke(state["messages"])
    return {"result": response.content}

builder = StateGraph(AgentState)
builder.add_node("my_agent", my_agent_node)
```

Key knobs: `StateGraph(State)`, `add_conditional_edges`, `checkpointer`, `interrupt_before`, `recursion_limit`.

---

## 12. Markdown File Roles (All Frameworks)

Understanding which markdown files configure runtime behaviour vs. serve other purposes prevents confusion:

| File | Runtime? | Purpose |
|------|----------|---------|
| `config/agents.yaml` | Yes | Agent role, goal, backstory, LLM, tools, flags (CrewAI) |
| `config/tasks.yaml` | Yes | Task description, expected output, agent assignment (CrewAI) |
| `prompts/*.md` | Yes | System prompt templates loaded at runtime; use `{variable}` substitution |
| `AGENTS.md` | No (dev-time) | Full agent + task API reference for AI coding assistants |
| `README.md` | No | Architecture documentation, agent roles, env vars, pipeline flow |
| `output/*.md` | Output only | Agent-generated reports — not configuration |

Only **YAML config files** and **prompt template `.md` files** directly control agent behaviour at runtime. All other `.md` files serve development-time or documentation purposes.

---

## 13. Pre-Commit Checklist

Before saving or committing a new or edited agent definition, verify:

- [ ] Agent passes the single-responsibility test (no "or" in the description)
- [ ] Name / role field is specific and unique across the agent set
- [ ] Model matches the agent's cognitive profile (see §4)
- [ ] Temperature is within the correct range for the task type (see §5)
- [ ] `max_tokens` is set to the minimum needed, not the model ceiling (see §5)
- [ ] Identity statement declares input, output, and out-of-scope in one paragraph (see §6)
- [ ] All four mandatory behavioral traits are present (see §7)
- [ ] Output schema has fully named and typed fields — no generic schemas (see §8)
- [ ] At least one example is present with real abbreviated input and output (see §9)
- [ ] Context contract declares the KB limit and truncation behaviour (see §10)
- [ ] Framework-specific placeholder sections are present and correctly named (see §11)
- [ ] If the agent has two modes → it has been split into two definitions (or flagged for splitting)
- [ ] The pipeline's orchestrator / planner role list has been updated if a new role was added
- [ ] The `README.md` for the project has been updated if the agent catalogue changed
