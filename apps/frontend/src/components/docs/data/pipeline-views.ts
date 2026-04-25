import type { Node, Edge } from "@xyflow/react"

export type PipelineNodeStyle = "normal" | "pause" | "user" | "completion" | "system"

export interface PipelineNodeData extends Record<string, unknown> {
  label: string
  sublabel?: string
  nodeStyle?: PipelineNodeStyle
  agentType?: "orchestrator" | "developer" | "reviewer" | "support" | "system"
}

export type PipelineView = "manual" | "auto_route" | "brainstorm"

function pos(col: number, row: number) {
  return { x: col * 220, y: row * 110 }
}

function n(
  id: string,
  col: number,
  row: number,
  data: PipelineNodeData
): Node<PipelineNodeData> {
  return { id, type: "pipeline", position: pos(col, row), data }
}

function e(id: string, source: string, target: string, label?: string): Edge {
  return {
    id,
    source,
    target,
    label,
    type: "smoothstep",
    style: { stroke: "rgba(255,255,255,0.6)", strokeWidth: 1.5 },
    labelStyle: { fill: "hsl(var(--muted-foreground))", fontSize: 10 },
  }
}

// Dashed animated edge — used for optional/feedback paths
function dash(id: string, source: string, target: string, label?: string): Edge {
  return {
    id,
    source,
    target,
    label,
    type: "smoothstep",
    animated: true,
    style: {
      stroke: "rgba(255,255,255,0.4)",
      strokeWidth: 1,
      strokeDasharray: "5 4",
      opacity: 0.6,
    },
    labelStyle: { fill: "hsl(var(--muted-foreground))", fontSize: 9 },
  }
}

// ─── Manual View ─────────────────────────────────────────────────────────────
//
// Row 0  User
// Row 1  Planner
// Row 2  Solution Designer
// Row 3  DB Architect (col 1)      Frontend Dev (col 3)
// Row 4  Backend Dev (col 1)
// Row 5  Unit Tester (col 1)       Integration Tester (col 3)
// Row 6  Debugger
// Row 7  BE Reviewer (col 1)       FE Reviewer (col 3)
// Row 8  Checkpoint Gate           (pause — reviewer_blockers gate)
// Row 9  DevOps
// Row 10 Docs Writer  (optional)
// Row 11 Completed
//
// Dashed edges: reviewer → developer (revision pass), testers → debugger (if fail),
//               reviewers → checkpoint gate (if 2nd-pass blocked)

const manualNodes: Node<PipelineNodeData>[] = [
  n("user",               2, 0,  { label: "User",                sublabel: "Submits task",            nodeStyle: "user" }),
  n("planner",            2, 1,  { label: "Planner",             sublabel: "openai/gpt-4o",           agentType: "orchestrator" }),
  n("token_inspector",    4, 1,  { label: "Token Inspector",     sublabel: "advisory",                agentType: "system" }),
  n("solution_designer",  2, 2,  { label: "Solution Designer",   sublabel: "openai/gpt-4o",           agentType: "support" }),
  n("db_architect",       1, 3,  { label: "DB Architect",        sublabel: "gemini/gemini-2.5-pro",   agentType: "developer" }),
  n("fe_dev",             3, 3,  { label: "Frontend Dev",        sublabel: "gemini/gemini-2.5-pro",   agentType: "developer" }),
  n("be_dev",             1, 4,  { label: "Backend Dev",         sublabel: "gemini/gemini-2.5-pro",   agentType: "developer" }),
  n("unit_tester",        1, 5,  { label: "Unit Tester",         sublabel: "gemini/gemini-2.0-flash", agentType: "support" }),
  n("int_tester",         3, 5,  { label: "Integration Tester",  sublabel: "gemini/gemini-2.5-pro",   agentType: "support" }),
  n("debugger",           2, 6,  { label: "Debugger",            sublabel: "if tests fail",           agentType: "support" }),
  n("reviewer_be",        1, 7,  { label: "Backend Reviewer",    sublabel: "openai/gpt-4o",           agentType: "reviewer" }),
  n("reviewer_fe",        3, 7,  { label: "Frontend Reviewer",   sublabel: "openai/gpt-4o",           agentType: "reviewer" }),
  n("checkpoint_gate",    2, 8,  { label: "Checkpoint Gate",     sublabel: "if 2nd-pass blocked",     nodeStyle: "pause" }),
  n("devops",             2, 9,  { label: "DevOps",              sublabel: "openai/gpt-4o-mini",      agentType: "developer" }),
  n("doc_writer",         2, 10, { label: "Docs Writer",         sublabel: "optional final node",     agentType: "support" }),
  n("completion",         2, 11, { label: "Completed",           nodeStyle: "completion" }),
]

const manualEdges: Edge[] = [
  e("u-pl",    "user",             "planner"),
  dash("pl-ti",  "planner",         "token_inspector", "advisory"),
  e("pl-sd",   "planner",          "solution_designer"),
  e("sd-db",   "solution_designer","db_architect"),
  e("sd-fe",   "solution_designer","fe_dev"),
  e("db-be",   "db_architect",     "be_dev"),
  e("be-ut",   "be_dev",           "unit_tester"),
  e("be-it",   "be_dev",           "int_tester"),
  e("fe-ut",   "fe_dev",           "unit_tester"),
  e("fe-it",   "fe_dev",           "int_tester"),
  dash("ut-dbg","unit_tester",     "debugger",          "if fail"),
  dash("it-dbg","int_tester",      "debugger",          "if fail"),
  e("be-rb",   "be_dev",           "reviewer_be"),
  e("fe-rf",   "fe_dev",           "reviewer_fe"),
  dash("rb-rev","reviewer_be",     "be_dev",            "↩ revision pass"),
  dash("rf-rev","reviewer_fe",     "fe_dev",            "↩ revision pass"),
  dash("rb-cp", "reviewer_be",     "checkpoint_gate",   "reviewer_blockers"),
  dash("rf-cp", "reviewer_fe",     "checkpoint_gate",   "reviewer_blockers"),
  e("be-dv",   "be_dev",           "devops"),
  e("fe-dv",   "fe_dev",           "devops"),
  e("dv-dw",   "devops",           "doc_writer"),
  e("dw-c",    "doc_writer",       "completion"),
  e("rb-c",    "reviewer_be",      "completion"),
  e("rf-c",    "reviewer_fe",      "completion"),
  e("dbg-c",   "debugger",         "completion"),
]

// ─── Auto-Route View ─────────────────────────────────────────────────────────
//
// Rows 0-3: User → Planner → Token Inspector → Awaiting Approval → User Approves
// Then same as manual shifted +5 rows (checkpoint gate at row 11)

const autoRouteNodes: Node<PipelineNodeData>[] = [
  n("user",               2, 0,  { label: "User",                sublabel: "Submits task",              nodeStyle: "user" }),
  n("planner",            2, 1,  { label: "Planner",             sublabel: "openai/gpt-4o",             agentType: "orchestrator" }),
  n("token_inspector",    2, 2,  { label: "Token Inspector",     sublabel: "gemini/gemini-2.0-flash",   agentType: "system" }),
  n("await_approval",     2, 3,  { label: "Awaiting Approval",   sublabel: "run paused",                nodeStyle: "pause" }),
  n("user_approves",      2, 4,  { label: "User Approves",       sublabel: "reviews plan + budget",     nodeStyle: "user" }),
  n("solution_designer",  2, 5,  { label: "Solution Designer",   sublabel: "openai/gpt-4o",             agentType: "support" }),
  n("db_architect",       1, 6,  { label: "DB Architect",        sublabel: "gemini/gemini-2.5-pro",     agentType: "developer" }),
  n("fe_dev",             3, 6,  { label: "Frontend Dev",        sublabel: "gemini/gemini-2.5-pro",     agentType: "developer" }),
  n("be_dev",             1, 7,  { label: "Backend Dev",         sublabel: "gemini/gemini-2.5-pro",     agentType: "developer" }),
  n("unit_tester",        1, 8,  { label: "Unit Tester",         sublabel: "gemini/gemini-2.0-flash",   agentType: "support" }),
  n("int_tester",         3, 8,  { label: "Integration Tester",  sublabel: "gemini/gemini-2.5-pro",     agentType: "support" }),
  n("debugger",           2, 9,  { label: "Debugger",            sublabel: "if tests fail",             agentType: "support" }),
  n("reviewer_be",        1, 10, { label: "Backend Reviewer",    sublabel: "openai/gpt-4o",             agentType: "reviewer" }),
  n("reviewer_fe",        3, 10, { label: "Frontend Reviewer",   sublabel: "openai/gpt-4o",             agentType: "reviewer" }),
  n("checkpoint_gate",    2, 11, { label: "Checkpoint Gate",     sublabel: "if 2nd-pass blocked",       nodeStyle: "pause" }),
  n("devops",             2, 12, { label: "DevOps",              sublabel: "openai/gpt-4o-mini",        agentType: "developer" }),
  n("doc_writer",         2, 13, { label: "Docs Writer",         sublabel: "optional final node",       agentType: "support" }),
  n("completion",         2, 14, { label: "Completed",           nodeStyle: "completion" }),
]

const autoRouteEdges: Edge[] = [
  e("u-pl",    "user",             "planner"),
  e("pl-ti",   "planner",          "token_inspector",   "suggests models"),
  e("ti-aa",   "token_inspector",  "await_approval",    "budget report"),
  e("aa-ua",   "await_approval",   "user_approves"),
  e("ua-sd",   "user_approves",    "solution_designer", "confirmed"),
  e("sd-db",   "solution_designer","db_architect"),
  e("sd-fe",   "solution_designer","fe_dev"),
  e("db-be",   "db_architect",     "be_dev"),
  e("be-ut",   "be_dev",           "unit_tester"),
  e("be-it",   "be_dev",           "int_tester"),
  e("fe-ut",   "fe_dev",           "unit_tester"),
  e("fe-it",   "fe_dev",           "int_tester"),
  dash("ut-dbg","unit_tester",     "debugger",          "if fail"),
  dash("it-dbg","int_tester",      "debugger",          "if fail"),
  e("be-rb",   "be_dev",           "reviewer_be"),
  e("fe-rf",   "fe_dev",           "reviewer_fe"),
  dash("rb-rev","reviewer_be",     "be_dev",            "↩ revision pass"),
  dash("rf-rev","reviewer_fe",     "fe_dev",            "↩ revision pass"),
  dash("rb-cp", "reviewer_be",     "checkpoint_gate",   "reviewer_blockers"),
  dash("rf-cp", "reviewer_fe",     "checkpoint_gate",   "reviewer_blockers"),
  e("be-dv",   "be_dev",           "devops"),
  e("fe-dv",   "fe_dev",           "devops"),
  e("dv-dw",   "devops",           "doc_writer"),
  e("dw-c",    "doc_writer",       "completion"),
  e("rb-c",    "reviewer_be",      "completion"),
  e("rf-c",    "reviewer_fe",      "completion"),
  e("dbg-c",   "debugger",         "completion"),
]

// ─── Brainstorm View ──────────────────────────────────────────────────────────
//
// Rows 0-4: User → PM → Multi-turn Q&A ↔ User → Planner
// Then same as manual shifted +5 rows (checkpoint gate at row 11)

const brainstormNodes: Node<PipelineNodeData>[] = [
  n("user",               2, 0,  { label: "User",                sublabel: "Submits task",              nodeStyle: "user" }),
  n("proj_mgr",           2, 1,  { label: "Project Manager",     sublabel: "openai/gpt-4o-mini",        agentType: "orchestrator" }),
  n("multi_turn",         2, 2,  { label: "Multi-turn Q&A",      sublabel: "0–3 rounds",                nodeStyle: "pause" }),
  n("user_reply",         2, 3,  { label: "User",                sublabel: "answers questions",         nodeStyle: "user" }),
  n("planner",            2, 4,  { label: "Planner",             sublabel: "openai/gpt-4o",             agentType: "orchestrator" }),
  n("solution_designer",  2, 5,  { label: "Solution Designer",   sublabel: "openai/gpt-4o",             agentType: "support" }),
  n("db_architect",       1, 6,  { label: "DB Architect",        sublabel: "gemini/gemini-2.5-pro",     agentType: "developer" }),
  n("fe_dev",             3, 6,  { label: "Frontend Dev",        sublabel: "gemini/gemini-2.5-pro",     agentType: "developer" }),
  n("be_dev",             1, 7,  { label: "Backend Dev",         sublabel: "gemini/gemini-2.5-pro",     agentType: "developer" }),
  n("unit_tester",        1, 8,  { label: "Unit Tester",         sublabel: "gemini/gemini-2.0-flash",   agentType: "support" }),
  n("int_tester",         3, 8,  { label: "Integration Tester",  sublabel: "gemini/gemini-2.5-pro",     agentType: "support" }),
  n("debugger",           2, 9,  { label: "Debugger",            sublabel: "if tests fail",             agentType: "support" }),
  n("reviewer_be",        1, 10, { label: "Backend Reviewer",    sublabel: "openai/gpt-4o",             agentType: "reviewer" }),
  n("reviewer_fe",        3, 10, { label: "Frontend Reviewer",   sublabel: "openai/gpt-4o",             agentType: "reviewer" }),
  n("checkpoint_gate",    2, 11, { label: "Checkpoint Gate",     sublabel: "if 2nd-pass blocked",       nodeStyle: "pause" }),
  n("devops",             2, 12, { label: "DevOps",              sublabel: "openai/gpt-4o-mini",        agentType: "developer" }),
  n("doc_writer",         2, 13, { label: "Docs Writer",         sublabel: "optional final node",       agentType: "support" }),
  n("completion",         2, 14, { label: "Completed",           nodeStyle: "completion" }),
]

const brainstormEdges: Edge[] = [
  e("u-pm",    "user",             "proj_mgr"),
  e("pm-mt",   "proj_mgr",         "multi_turn",        "generates question"),
  e("mt-ur",   "multi_turn",       "user_reply"),
  e("ur-pm",   "user_reply",       "proj_mgr",          "answer feeds back"),
  e("pm-pl",   "proj_mgr",         "planner",           "produces brief"),
  e("pl-sd",   "planner",          "solution_designer"),
  e("sd-db",   "solution_designer","db_architect"),
  e("sd-fe",   "solution_designer","fe_dev"),
  e("db-be",   "db_architect",     "be_dev"),
  e("be-ut",   "be_dev",           "unit_tester"),
  e("be-it",   "be_dev",           "int_tester"),
  e("fe-ut",   "fe_dev",           "unit_tester"),
  e("fe-it",   "fe_dev",           "int_tester"),
  dash("ut-dbg","unit_tester",     "debugger",          "if fail"),
  dash("it-dbg","int_tester",      "debugger",          "if fail"),
  e("be-rb",   "be_dev",           "reviewer_be"),
  e("fe-rf",   "fe_dev",           "reviewer_fe"),
  dash("rb-rev","reviewer_be",     "be_dev",            "↩ revision pass"),
  dash("rf-rev","reviewer_fe",     "fe_dev",            "↩ revision pass"),
  dash("rb-cp", "reviewer_be",     "checkpoint_gate",   "reviewer_blockers"),
  dash("rf-cp", "reviewer_fe",     "checkpoint_gate",   "reviewer_blockers"),
  e("be-dv",   "be_dev",           "devops"),
  e("fe-dv",   "fe_dev",           "devops"),
  e("dv-dw",   "devops",           "doc_writer"),
  e("dw-c",    "doc_writer",       "completion"),
  e("rb-c",    "reviewer_be",      "completion"),
  e("rf-c",    "reviewer_fe",      "completion"),
  e("dbg-c",   "debugger",         "completion"),
]

// ─── Exports ──────────────────────────────────────────────────────────────────

export const PIPELINE_VIEWS: Record<
  PipelineView,
  { nodes: Node<PipelineNodeData>[]; edges: Edge[] }
> = {
  manual:     { nodes: manualNodes,     edges: manualEdges },
  auto_route: { nodes: autoRouteNodes,  edges: autoRouteEdges },
  brainstorm: { nodes: brainstormNodes, edges: brainstormEdges },
}
