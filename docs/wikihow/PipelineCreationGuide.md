# Pipeline Creation Guide

This guide explains how to assemble a set of agents into a working pipeline. It synthesises patterns from the three example projects in this repository — agentic-flow (ExampleProject1), and the four-framework catalog (ExampleProject2/3: CrewAI, AutoGen, Agno, LangGraph).

**Prerequisites:** Read `wikihow/AgentCreationGuide.md` first. A pipeline is only as good as the agents it connects.

**Relationship to other guides:**
- `wikihow/AgentCreationGuide.md` — how to design and configure the individual agents that go into a pipeline.
- `wikihow/AgentBestPractice.md` — deep-dive on the agentic-flow agent file format and DAG position rules.

---

## 1. Pipeline Topology Patterns

Choose the topology that matches the task's structural requirements before writing any code.

| Topology | Description | When to use | Framework examples |
|----------|-------------|-------------|-------------------|
| **Sequential** | Each agent runs in order; output of step N is input to step N+1 | Strict output-to-input chaining; no branching needed | CrewAI `Process.sequential`; AutoGen sequential multi-task chats; agentic-flow linear Worker phases |
| **Hierarchical** | A manager LLM dynamically delegates subtasks to worker agents | Unknown task decomposition; delegation with unknowns | CrewAI `Process.hierarchical`; LangGraph supervisor pattern; agentic-flow hierarchical swarm |
| **Graph with cycles** | Nodes with conditional edges; can revisit nodes on failure or reflection | Retry logic; self-reflection; RAG grading; test-fix loops | LangGraph `StateGraph` + conditional edges; AutoGen Agent Optimizer; agentic-flow loop policy |
| **Parallel** | Two or more agents run simultaneously, their outputs merged | Independent subtasks (e.g. unit tester + integration tester) | CrewAI parallel tasks; agentic-flow parallel phase execution |
| **Swarm / mesh** | Agents self-organise via peer-to-peer coordination | Large-scale parallel exploration; no fixed orchestration order | agentic-flow QUIC mesh / P2P swarm; AutoGen group chat with custom speaker selection |

**Decision rule:** start with the simplest topology that solves the problem. Sequential pipelines are the easiest to debug. Only add cycles or swarms when the task genuinely requires them.

---

## 2. Designing the Agent DAG

A Directed Acyclic Graph (DAG) is the map of which agent runs when and what it depends on.

### 2.1 Standard DAG order (agentic-flow reference)

```
project_manager (brainstorm only)
    ↓
planner
    ↓
solution_designer                         ← no dependencies; always first specialist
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
documentation_writer                      (optional)
```

Adapt this pattern to your domain: the key principle is that agents with no dependency on each other run in parallel, while agents that consume a predecessor's output are placed downstream.

### 2.2 DAG rules

- Every agent's `description` field must state where in the DAG it runs.
- Upstream agents must not import concepts from downstream agents.
- Utility agents (e.g. `context_summarizer`) are inserted by the orchestrator automatically — they do not appear in the planner's output.
- Conditional agents (e.g. `debugger`) are gated by a success criterion, not always triggered.
- A new agent role requires updating the planner's available-roles list.

### 2.3 Preventing cycles

- In sequential / hierarchical topologies, cycles are illegal — a predecessor must never depend on a successor.
- In graph topologies (LangGraph, agentic-flow loop policy), cycles are intentional but must be bounded by `max_iter` / `recursion_limit`.
- Always define a `successCriteria` or termination condition before allowing a cycle.

---

## 3. Data Flow Between Agents

### 3.1 Context injection (agentic-flow / prompt-template pattern)

The orchestrator injects upstream outputs into each agent's prompt via placeholder substitution:

```
{{dependencies_output}}  →  serialised JSON of all upstream agents' outputs
{{task_description}}     →  the specific task for this agent this run
```

Each agent declares a Context Contract (KB limit) so the orchestrator knows when to insert a `context_summarizer` automatically.

### 3.2 Shared state (LangGraph)

All nodes read from and write to a single typed `State` object. Only return the keys you changed; the graph merges them.

```python
class PipelineState(TypedDict):
    messages: Annotated[list, operator.add]
    plan: str
    code: str
    test_result: str
    review: str
```

### 3.3 Message passing (AutoGen)

Agents exchange natural-language messages. The `GroupChatManager` routes turns. Tool outputs are automatically appended to the conversation history.

### 3.4 Crew output chaining (CrewAI)

Each task's `output` is automatically passed as `context` to downstream tasks that list it as a dependency:

```yaml
# config/tasks.yaml
write_task:
  description: "Write the report based on the research."
  expected_output: "A full markdown report."
  agent: writer
  context: [research_task]        # explicit upstream dependency
```

---

## 4. Framework-Specific Pipeline Wiring

### 4.1 agentic-flow — Workers and Swarms

**Worker (sequential phase pipeline):**

```typescript
const worker: CustomWorkerDefinition = {
  name: "security-scan-worker",
  description: "Runs a full security scan pipeline",
  triggers: ["security-scan"],
  phases: [
    "file-discovery",
    "pattern-extraction",
    "security-analysis",
    "summarization",
  ],
  capabilities: {
    onnxEmbeddings: false,
    vectorDb: false,
    sonaLearning: false,
    reasoningBank: false,
  },
  fileFilter: {
    include: ["**/*.ts", "**/*.js"],
    exclude: ["node_modules/**"],
    maxFileSizeKb: 500,
    maxDepth: 10,
  },
  output: { format: "markdown", destination: "reports/" },
};
```

**Orchestration input:**

```typescript
const run: OrchestrateTaskInput = {
  description: "Full security audit of the payments module",
  strategy: "hierarchical",
  priority: "high",
  loopPolicy: {
    maxIterations: 3,
    successCriteria: ["tests", "lint"],
    retryPolicy: { backoff: "exponential", onFailureClass: ["LintError"] },
    budgetLimits: { tokens: 500000, timeMs: 120000, costUsd: 2.0 },
  },
  seedMemory: [{ key: "project_context", value: "payments module v3" }],
  acceptanceCriteria: "All security findings resolved or documented",
};
```

**Swarm topologies:**

| Topology | Use case | Config flag |
|----------|---------|-------------|
| `mesh` | Peer-to-peer; every agent can talk to every other | `topology: "mesh"` |
| `hierarchical` | One coordinator delegates to workers | `topology: "hierarchical"` |
| `ring` | Each agent passes output to the next in a ring | `topology: "ring"` |
| `star` | Central hub; all agents report to one coordinator | `topology: "star"` |

---

### 4.2 CrewAI — Crew and Flow

**Sequential or hierarchical Crew:**

```python
from crewai import Crew, Process
from crewai.project import CrewBase, crew

@CrewBase
class ResearchWriteCrew:
    agents_config = "config/agents.yaml"
    tasks_config  = "config/tasks.yaml"

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,             # auto-collected from @agent methods
            tasks=self.tasks,               # auto-collected from @task methods
            process=Process.sequential,     # or Process.hierarchical
            manager_llm="openai/gpt-4o",   # required for hierarchical
            memory=True,
            verbose=True,
        )
```

**Event-driven Flow (multi-crew pipeline):**

```python
from crewai.flow.flow import Flow, listen, start, router

class ResearchWriteFlow(Flow):
    @start()
    def research(self):
        return ResearchCrew().crew().kickoff(inputs={"topic": self.state.topic})

    @listen(research)
    def write(self, research_output):
        return WriterCrew().crew().kickoff(inputs={"research": research_output})

    @router(write)
    def quality_gate(self, draft):
        return "publish" if draft.quality_score > 0.8 else "revise"

    @listen("revise")
    def revise(self, draft):
        return EditorCrew().crew().kickoff(inputs={"draft": draft})

    @listen("publish")
    def publish(self, final):
        return final
```

---

### 4.3 AutoGen — GroupChat

**Multi-agent group chat:**

```python
from autogen import GroupChat, GroupChatManager

group_chat = GroupChat(
    agents=[planner, coder, reviewer],
    messages=[],
    max_round=12,
    speaker_selection_method="auto",   # auto | round_robin | random | custom_fn
)
manager = GroupChatManager(groupchat=group_chat, llm_config=llm_config)
user_proxy.initiate_chat(manager, message="Build a REST API for user auth.")
```

**Sequential multi-agent chain (no group chat):**

```python
# Each agent's reply feeds the next initiate_chat call
result_1 = user_proxy.initiate_chat(planner, message="Plan the auth API.")
result_2 = user_proxy.initiate_chat(coder, message=result_1.summary)
result_3 = user_proxy.initiate_chat(reviewer, message=result_2.summary)
```

---

### 4.4 Agno — Team

```python
from agno.team import Team
from agno.models.openai import OpenAIChat

analysis_team = Team(
    name="Market Analysis Team",
    agents=[researcher, analyst, writer],
    mode="coordinate",          # coordinate | route | collaborate
    model=OpenAIChat(id="gpt-4o"),
    instructions=["Produce a final markdown report.", "Cite all sources."],
    markdown=True,
)
analysis_team.print_response("Write a market report on EV adoption.")
```

| `mode` | Behaviour |
|--------|-----------|
| `coordinate` | Team leader delegates tasks to agents sequentially |
| `route` | Team leader picks one agent per query |
| `collaborate` | All agents contribute; leader synthesises |

---

### 4.5 LangGraph — StateGraph

**Full custom pipeline:**

```python
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

builder = StateGraph(PipelineState)
builder.add_node("planner", planner_node)
builder.add_node("coder", coder_node)
builder.add_node("tester", tester_node)
builder.add_node("reviewer", reviewer_node)

builder.set_entry_point("planner")
builder.add_edge("planner", "coder")
builder.add_edge("coder", "tester")
builder.add_conditional_edges(
    "tester",
    route_after_test,                  # returns "reviewer" or "coder"
    {"reviewer": "reviewer", "coder": "coder"},
)
builder.add_edge("reviewer", END)

graph = builder.compile(checkpointer=MemorySaver())
result = graph.invoke({"messages": [("user", "Build the auth service")]})
```

**Multi-agent supervisor:**

```python
from langgraph_supervisor import create_supervisor

workflow = create_supervisor(
    agents=[research_agent, writing_agent],
    model=ChatOpenAI(model="gpt-4o"),
    prompt="You are a supervisor. Delegate tasks to the right agent.",
)
app = workflow.compile()
```

---

## 5. Human-in-the-Loop Checkpoints

Insert human checkpoints only where a human decision genuinely cannot be automated.

| Framework | Mechanism |
|-----------|-----------|
| agentic-flow | `loopPolicy.successCriteria: ["custom"]` with a custom evaluator that pauses |
| CrewAI | `human_input: true` on a Task definition pauses for console approval |
| AutoGen | `human_input_mode: "ALWAYS"` or `"TERMINATE"` on `UserProxyAgent` |
| Agno | Manual: inspect output before next `agent.run()` call |
| LangGraph | `interrupt_before=["node_name"]` or `interrupt_after=["node_name"]` on compile |

---

## 6. Memory and Persistence

| Scope | agentic-flow | CrewAI | AutoGen | Agno | LangGraph |
|-------|-------------|--------|---------|------|-----------|
| In-session | Memory Plane (SQLite) | `memory=True` short-term | Conversation history list | `AgentMemory` | State object |
| Cross-session | ReasoningBank (WASM HNSW) | Long-term memory (Mem0 / ChromaDB) | External DB via tools | `SqliteAgentStorage` | Checkpointer (Sqlite / Postgres) |
| Shared across agents | `seedMemory()` / `searchMemory()` | Entity memory | GroupChat message history | Shared knowledge base | Shared StateGraph keys |

**Rule:** always configure a persistence layer for pipelines that run longer than a single session or that may need to resume after failure.

---

## 7. Loop Policy and Retry

For pipelines that include cycles or retry logic, define bounds explicitly.

### agentic-flow `loopPolicy`

```typescript
loopPolicy: {
  maxIterations: 5,
  successCriteria: ["tests", "lint", "typecheck"],  // built-in checks
  retryPolicy: {
    backoff: "exponential",                          // linear | exponential | fixed
    onFailureClass: ["LintError", "TestFailure"],    // which errors trigger retry
  },
  budgetLimits: {
    tokens: 1000000,
    timeMs: 300000,
    costUsd: 5.0,
  },
}
```

### LangGraph `recursion_limit`

```python
graph.invoke(state, config={"recursion_limit": 10})
```

### AutoGen `max_consecutive_auto_reply`

```python
UserProxyAgent(max_consecutive_auto_reply=10, ...)
```

**Rule:** every cycle in a pipeline must have a termination condition. An uncapped loop is a production incident waiting to happen.

---

## 8. Observability and Hooks

### agentic-flow hooks

17 hook types; the most commonly needed:

| Hook type | When it fires | Use case |
|-----------|-------------|---------|
| `pre-task` | Before each agent run | Inject dynamic context; validate inputs |
| `post-task` | After each agent run | Log outputs; update memory; trigger notifications |
| `post-edit` | After a file is modified | Run linter; update embeddings |
| `session-end` | When the orchestration run completes | Persist summary; send report |
| `metrics` | Periodically | Collect token counts, latency, cost |

Hook helpers live in `.claude/helpers/` (e.g. `hook-handler.cjs`, `learning-service.mjs`).

### Other frameworks

| Framework | Observability mechanism |
|-----------|------------------------|
| AutoGen | AgentOps integration (`agentops.init()`); tracks LLM calls, tool usage, errors |
| LangGraph | LangSmith tracing; OTel via community contributions |
| CrewAI | Built-in `verbose=True`; CrewAI AMP dashboard for deployed crews |
| Agno | `show_tool_calls=True`; plug in any logging backend via `storage` |

---

## 9. Recommended Project Skeleton

Use this layout as a starting point for any agent pipeline project:

```
my_pipeline_project/
│
├── .env                        # API keys and secrets — never committed
├── .env.example                # Template of required env vars
├── README.md                   # Architecture, agent roles, env vars, pipeline flow
├── pyproject.toml / requirements.txt
│
├── src/
│   └── my_pipeline/
│       ├── config/
│       │   ├── agents.yaml     # Agent role, goal, backstory, LLM, tools (CrewAI)
│       │   └── tasks.yaml      # Task description, expected output, agent assignment
│       │
│       ├── agents/             # Agent definitions — one file per role
│       │   ├── planner.py
│       │   ├── researcher.py
│       │   └── writer.py
│       │
│       ├── tools/              # Custom tool implementations
│       │   ├── web_search.py
│       │   └── db_query.py
│       │
│       ├── prompts/            # Runtime system-prompt templates (*.md with {vars})
│       │   ├── researcher.md
│       │   └── writer.md
│       │
│       ├── knowledge/          # Knowledge base loaders / vector DB setup
│       │   └── loader.py
│       │
│       ├── workflows/          # Crew / Flow / Graph / Team / Worker definitions
│       │   └── pipeline.py
│       │
│       └── main.py             # Entry point — accepts inputs, runs pipeline, prints output
│
├── notebooks/                  # Exploratory Jupyter notebooks
│   └── prototype.ipynb
│
└── tests/
    └── test_tools.py
```

**Minimum `.env` variables:**

```env
# Model provider (choose one or more)
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...

# Observability (optional but recommended)
AGENTOPS_API_KEY=...
LANGSMITH_API_KEY=...

# Vector DB (if using RAG)
POSTGRES_URL=postgresql://user:pass@localhost/db

# Domain APIs (project-specific)
SERPER_API_KEY=...
```

---

## 10. Framework Selection Guide

| Scenario | Recommended framework |
|----------|-----------------------|
| Multiple agents with defined roles collaborating on a document or report | **CrewAI** |
| Conversational back-and-forth between agents; code generation with execution | **AutoGen** |
| Quick single-purpose agent with tools and optional RAG | **Agno** |
| Stateful, conditional workflows with retry loops, RAG grading, or self-reflection | **LangGraph** |
| Human approval checkpoints mid-pipeline | LangGraph (`interrupt_before`) or AutoGen (`human_input_mode`) |
| Large-scale parallel exploration; distributed agent coordination | **agentic-flow** swarm |
| Integrating multiple frameworks in one pipeline | CrewAI Flows + LangGraph |

---

## 11. Pre-Commit Checklist

Before saving or committing a pipeline definition, verify:

- [ ] Topology is chosen for a structural reason, not convenience (see §1)
- [ ] DAG has no unintended cycles; all cycles are bounded by a termination condition (see §2)
- [ ] Every agent's position in the DAG is declared in its description
- [ ] Data flow between agents is explicit — no implicit side-channels (see §3)
- [ ] Framework-specific wiring uses the correct primitives for the chosen topology (see §4)
- [ ] Human-in-the-loop checkpoints are placed only where required; not overused (see §5)
- [ ] A persistence layer is configured if the pipeline spans sessions or may need to resume (see §6)
- [ ] Every cycle in the pipeline has a `max_iter` / `recursion_limit` / `maxIterations` bound (see §7)
- [ ] At least one observability mechanism is wired (logging, hooks, AgentOps, or LangSmith) (see §8)
- [ ] Project skeleton has `.env.example` listing all required keys (see §9)
- [ ] `README.md` documents the pipeline architecture, agent roles, and how to run it
- [ ] The planner's available-roles list is updated if new agent roles were added
