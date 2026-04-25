"use client";
import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Trash2 } from "lucide-react";
import { Job, Run, SSEEventType, SubtaskSuggestion, ConversationTurn, HumanInputRequiredPayload, TokenBudgetReport, CheckpointRequiredPayload } from "@/lib/types";
import { getJobs, getRun } from "@/lib/api";
import { JobCard } from "./JobCard";
import { SSEStream } from "./SSEStream";
import { PlannerReview } from "./PlannerReview";
import { BrainstormChat } from "./BrainstormChat";
import { CheckpointCard } from "./CheckpointCard";

interface Props {
  runId: string;
}

export function RunView({ runId }: Props) {
  const router = useRouter();
  const [run, setRun] = useState<Run | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [tokensByJob, setTokensByJob] = useState<Record<string, string>>({});
  const [runFailed, setRunFailed] = useState<string | null>(null);
  const [plannerSuggestions, setPlannerSuggestions] = useState<SubtaskSuggestion[] | null>(null);
  const [tokenBudgetReport, setTokenBudgetReport] = useState<TokenBudgetReport | null | undefined>(undefined);
  const [currentQuestion, setCurrentQuestion] = useState<HumanInputRequiredPayload | null>(null);
  const [activeCheckpoint, setActiveCheckpoint] = useState<CheckpointRequiredPayload | null>(null);
  const [fallbackMessages, setFallbackMessages] = useState<Record<string, string>>({});
  const [warningsByJob, setWarningsByJob] = useState<Record<string, string>>({});
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [deleting, setDeleting] = useState(false);

  async function handleDelete() {
    setDeleting(true);
    try {
      await deleteRun(runId);
      router.push("/");
    } catch {
      setDeleting(false);
      setShowDeleteModal(false);
    }
  }

  const refreshAll = useCallback(() => {
    getRun(runId).then(setRun);
    getJobs(runId).then(setJobs);
  }, [runId]);

  useEffect(() => {
    refreshAll();
  }, [runId, refreshAll]);

  // Recover planner review state from job outputs when SSE event was missed (page load / refresh).
  useEffect(() => {
    if (run?.status !== "awaiting_approval" || plannerSuggestions !== null || jobs.length === 0) return;

    const plannerJob = jobs.find(j => j.role === "planner" && j.status === "completed");
    const inspectorJob = jobs.find(j => j.role === "token_inspector" && j.status === "completed");

    if (!plannerJob?.output) return;
    const out = plannerJob.output as Record<string, unknown>;
    if (out.type !== "subtask_list" || !Array.isArray(out.subtasks)) return;

    const subtasks = (out.subtasks as Array<Record<string, unknown>>).map((st) => ({
      index: st.index as number,
      role: st.role as string,
      description: st.description as string,
      suggested_model: (st.model as string) ?? "",
      complexity: (st.complexity as number) ?? null,
      estimated_tokens: (st.estimated_tokens as number) ?? null,
      depends_on: (st.depends_on as number[]) ?? [],
    })) as SubtaskSuggestion[];

    setPlannerSuggestions(subtasks);

    if (inspectorJob?.output) {
      const iOut = inspectorJob.output as Record<string, unknown>;
      setTokenBudgetReport(iOut.type === "token_budget_report" ? iOut as unknown as TokenBudgetReport : null);
    } else {
      setTokenBudgetReport(null);
    }
  }, [run?.status, plannerSuggestions, jobs]);

  const handleSSEEvent = useCallback(
    (type: SSEEventType, payload: Record<string, unknown>) => {
      if (type === "job_token") {
        const jobId = payload.job_id as string;
        const token = payload.token as string;
        setTokensByJob((prev) => ({ ...prev, [jobId]: (prev[jobId] ?? "") + token }));
      }
      if (type === "job_completed" || type === "job_started" || type === "job_failed") {
        refreshAll();
      }
      if (type === "job_provider_fallback") {
        const jobId = payload.job_id as string;
        const newModel = payload.new_model as string;
        setFallbackMessages(prev => ({...prev, [jobId]: `Provider failed. Fell back to ${newModel}.`}));
        refreshAll();
      }
      if (type === "job_token_warning") {
        const jobId = payload.job_id as string;
        const msg = `Estimated ${payload.estimated_tokens} tokens exceeds configured max of ${payload.max_tokens} for ${payload.model}. Job will still run.`;
        setWarningsByJob(prev => ({...prev, [jobId]: msg}));
      }
      if (type === "job_timeout_warning") {
        const jobId = payload.job_id as string;
        const mins = Math.round((payload.threshold_seconds as number) / 60);
        setWarningsByJob(prev => ({...prev, [jobId]: `${payload.role} has been running for ${mins} min. The job is still running.`}));
      }
      if (type === "planner_review") {
        setPlannerSuggestions(payload.subtasks as SubtaskSuggestion[]);
        setTokenBudgetReport((payload.token_budget_report as TokenBudgetReport) ?? null);
        refreshAll();
      }
      if (type === "human_input_required") {
        setCurrentQuestion(payload as unknown as HumanInputRequiredPayload);
        refreshAll();
      }
      if (type === "checkpoint_required") {
        setActiveCheckpoint(payload as unknown as CheckpointRequiredPayload);
        refreshAll();
      }
      if (type === "run_failed") {
        setRunFailed((payload.error as string) ?? "Run failed");
      }
      if (type === "run_completed") {
        refreshAll();
      }
    },
    [runId, refreshAll]
  );

  function onApproved() {
    setPlannerSuggestions(null);
    setTokenBudgetReport(undefined);
    refreshAll();
  }

  function onCheckpointResolved() {
    setActiveCheckpoint(null);
    refreshAll();
  }
  
  const isBrainstorming = run?.status === "awaiting_human_input" || (run?.brainstorm_enabled && run.status === "pending" && !jobs.some(j => j.role === 'planner'));

  return (
    <div className="max-w-2xl mx-auto p-6 flex flex-col gap-4">
      <SSEStream runId={runId} onEvent={handleSSEEvent} />

      <div className="flex justify-end">
        <button
          onClick={() => setShowDeleteModal(true)}
          className="flex items-center gap-1.5 text-xs text-muted-foreground hover:text-red-400 transition-colors px-2 py-1 rounded hover:bg-red-950/30"
        >
          <Trash2 size={14} />
          Delete run
        </button>
      </div>

      {showDeleteModal && (
        <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4">
          <div className="bg-background border border-border rounded-lg p-6 max-w-sm w-full flex flex-col gap-4 shadow-xl">
            <h2 className="text-base font-semibold text-foreground">Delete this run?</h2>
            <p className="text-sm text-muted-foreground">
              This will permanently delete this run and all agent inputs, outputs, and token history. This cannot be undone.
            </p>
            <div className="flex gap-2 justify-end">
              <button
                onClick={() => setShowDeleteModal(false)}
                disabled={deleting}
                className="px-4 py-2 text-sm rounded border border-border text-foreground hover:bg-accent transition-colors disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                onClick={handleDelete}
                disabled={deleting}
                className="px-4 py-2 text-sm rounded bg-red-600 text-white hover:bg-red-700 transition-colors disabled:opacity-50"
              >
                {deleting ? "Deleting…" : "Delete"}
              </button>
            </div>
          </div>
        </div>
      )}

      {runFailed && (
        <div className="rounded-lg bg-red-950 border border-red-800 p-4 text-red-200 text-sm">
          {runFailed}
        </div>
      )}

      {isBrainstorming && (
          <BrainstormChat
            runId={runId}
            history={run?.brainstorm_history ?? []}
            currentQuestion={currentQuestion}
            onUpdate={refreshAll}
          />
      )}

      {run?.status === "awaiting_approval" && plannerSuggestions && (
        <PlannerReview
          runId={runId}
          subtasks={plannerSuggestions}
          tokenBudgetReport={tokenBudgetReport ?? null}
          onApproved={onApproved}
        />
      )}

      {run?.status === "awaiting_checkpoint" && activeCheckpoint && (
        <CheckpointCard
          runId={runId}
          payload={activeCheckpoint}
          onResolved={onCheckpointResolved}
        />
      )}

      {jobs.map((job) => (
        <JobCard key={job.id} job={job} runId={runId} tokens={tokensByJob[job.id] ?? ""} fallbackMessage={fallbackMessages[job.id]} warningMessage={warningsByJob[job.id]} onRefresh={refreshAll} />
      ))}
    </div>
  );
}

