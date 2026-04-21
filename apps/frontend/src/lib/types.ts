export type RunStatus = "pending" | "running" | "completed" | "failed";
export type JobStatus = "pending" | "ready" | "running" | "completed" | "failed";

export interface Run {
  id: string;
  task_description: string;
  routing_mode: "manual" | "auto_route";
  pm_model: string;
  brainstorm_enabled: boolean;
  status: RunStatus;
  created_at: string;
  completed_at: string | null;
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
}

export interface CreateRunRequest {
  task_description: string;
  routing_mode: "manual" | "auto_route";
  pm_model: string;
  brainstorm_enabled: boolean;
}

export type SSEEventType =
  | "run_started"
  | "job_started"
  | "job_token"
  | "job_completed"
  | "job_failed"
  | "human_input_required"
  | "run_completed"
  | "run_failed"
  | "ping";

export interface SSEEvent {
  type: SSEEventType;
  payload: Record<string, unknown>;
}
