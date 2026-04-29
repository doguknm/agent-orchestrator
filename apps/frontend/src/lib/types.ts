export type RunStatus = "pending" | "running" | "awaiting_human_input" | "awaiting_approval" | "awaiting_checkpoint" | "completed" | "failed";
export type JobStatus = "pending" | "ready" | "running" | "completed" | "failed" | "superseded" | "cancelled";

export type SSEEventType =
  | "run_started"
  | "job_started"
  | "job_token"
  | "job_completed"
  | "job_failed"
  | "job_provider_fallback"
  | "planner_review"
  | "human_input_required"
  | "checkpoint_required"
  | "run_completed"
  | "run_failed"
  | "ping"
  | "job_token_warning"
  | "job_timeout_warning";

export type CheckpointType =
  | "reviewer_blockers"
  | "tester_failed"
  | "parse_error"
  | "provider_exhausted"
  | "job_timeout"
  | "user_stop";

export const STOPPABLE_ROLES = new Set([
  "planner",
  "token_inspector",
  "database_architect",
  "backend_developer",
  "frontend_developer",
]);

export type CheckpointAction =
  | "retry"
  | "retry_with_model"
  | "approve"
  | "abort";

export interface CheckpointRequiredPayload {
  run_id: string;
  job_id: string;
  job_index: number;
  role: string;
  checkpoint_type: CheckpointType;
  context_summary: string;
  offending_output: Record<string, unknown> | null;
  available_actions: CheckpointAction[];
  downstream_job_indexes: number[];
}

export type PreferredProvider = "openai" | "gemini" | "anthropic" | "local" | "deepseek" | "ollama-cloud" | null;

export interface SubtaskSuggestion {
  index: number;
  role: string;
  description: string;
  suggested_model: string;
  complexity: number | null;
  estimated_tokens: number | null;
  depends_on: number[];
}

export interface ModelInfo {
  id: string;
  provider_id: string;
  display_name: string;
  context_limit: number;
  output_limit: number;
  supports_brainstorm: boolean;
  supports_json: boolean;
  cost_tier: number;
}

export interface ProviderInfo {
  id: string;
  name: string;
  is_configured: boolean;
  models: ModelInfo[];
}

export interface ConversationTurn {
  role: "pm" | "user";
  content: string;
}

export interface HumanInputRequiredPayload {
  question: string;
  options: string[];
  context_summary: string;
}

export interface Run {
  id: string;
  task_description: string;
  routing_mode: "manual" | "auto_route";
  pm_model: string;
  brainstorm_enabled: boolean;
  preferred_provider: PreferredProvider;
  agent_models: Record<string, string> | null;
  status: RunStatus;
  created_at: string;
  completed_at: string | null;
  brainstorm_history: ConversationTurn[] | null;
}

export interface Job {
  id: string;
  run_id: string;
  index: number;
  role: string;
  model: string;
  description: string;
  depends_on: number[];
  status: JobStatus;
  output: Record<string, unknown> | null;
  complexity: number | null;
  estimated_tokens: number | null;
  started_at: string | null;
  completed_at: string | null;
  // Checkpoint fields (migration 007)
  checkpoint_reason: string | null;
  superseded_by: string | null;
  retry_of: string | null;
}

export interface CreateRunRequest {
  task_description: string;
  routing_mode: "manual" | "auto_route";
  pm_model: string;
  brainstorm_enabled: boolean;
  preferred_provider: PreferredProvider;
  agent_models: Record<string, string> | null;
  client_id?: string;
}

export interface SSEEvent {
  type: SSEEventType;
  payload: Record<string, unknown>;
}

export interface ApiKeyStatus {
  provider_id: string;
  key_name: string;
  is_set: boolean;
  preview: string;
}

export interface TokenLimit {
  model: string;
  max_tokens: number | null;
  is_default: boolean;
}

export interface PerJobBudget {
  index: number;
  role: string;
  model: string;
  complexity: number | null;
  planner_estimate: number | null;
  inspector_estimate: number;
  source: "historical" | "baseline";
  data_points: number | null;
  exceeds_limit: boolean;
  limit: number | null;
}

export interface BudgetWarning {
  index: number;
  role: string;
  issue: string;
}

export interface RoutingSuggestion {
  role: string;
  complexity: number;
  most_used_model: string;
  recommended_model: string;
  avg_cost_most_used: number;
  avg_cost_recommended: number;
  estimated_savings_pct: number;
  data_points: number;
}

export interface TokenBudgetReport {
  total_estimated_tokens: number;
  confidence: "high" | "medium" | "low";
  per_job: PerJobBudget[];
  warnings: BudgetWarning[];
  routing_suggestions?: RoutingSuggestion[];
}

export interface TokenHistoryEntry {
  role: string;
  model: string;
  complexity: number | null;
  avg_actual_tokens: number;
  avg_estimated_tokens: number | null;
  data_points: number;
  accuracy_pct: number | null;
}

export interface RunSummary {
  id: string;
  task_description: string;
  status: string;
  created_at: string;
}

export interface UnknownModelStat {
  model_string: string;
  total_requests: number;
  clients: string[];
  first_seen: string;
  last_seen: string;
}
