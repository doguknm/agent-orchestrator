"use client";
import { useState } from "react";
import { CheckpointRequiredPayload, CheckpointAction } from "@/lib/types";
import { approveCheckpoint, retryCheckpoint, abortCheckpoint } from "@/lib/api";
import { Button } from "@/components/ui/button";
import {
  Select, SelectContent, SelectGroup, SelectItem,
  SelectLabel, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { useProviders } from "@/lib/useProviders";
import { MODEL_GROUPS } from "@/lib/models";

const CHECKPOINT_LABEL: Record<string, string> = {
  reviewer_blockers:  "Reviewer — open blockers",
  tester_failed:      "Tester — test failures",
  parse_error:        "Parse error",
  provider_exhausted: "All providers failed",
  job_timeout:        "Job timed out",
  user_stop:          "Job Stopped",
};

interface Props {
  runId: string;
  payload: CheckpointRequiredPayload;
  onResolved: () => void;
}

export function CheckpointCard({ runId, payload, onResolved }: Props) {
  const { providers } = useProviders();
  const [loading, setLoading] = useState(false);
  const [selectedModel, setSelectedModel] = useState<string>("");

  const providerMap = providers ? new Map(providers.map((p) => [p.id, p])) : null;
  const hasDownstream = payload.downstream_job_indexes.length > 0;
  const needsModelPicker = payload.available_actions.includes("retry_with_model");

  const checkpointLabel =
    payload.checkpoint_type === "user_stop" && payload.available_actions.includes("approve")
      ? "Job Intercepted"
      : (CHECKPOINT_LABEL[payload.checkpoint_type] ?? payload.checkpoint_type);

  function isProviderConfigured(modelId: string): boolean {
    const prefix = modelId.split("/")[0];
    const providerId = prefix.startsWith("claude-") ? "anthropic" : prefix;
    return providerMap?.get(providerId)?.is_configured ?? false;
  }

  async function handleAction(action: CheckpointAction) {
    setLoading(true);
    try {
      if (action === "approve") {
        await approveCheckpoint(runId, payload.job_index);
      } else if (action === "retry" || action === "retry_with_model") {
        await retryCheckpoint(runId, payload.job_index, selectedModel || undefined);
      } else if (action === "abort") {
        await abortCheckpoint(runId, payload.job_index);
      }
      onResolved();
    } catch (err) {
      console.error("Checkpoint action failed:", err);
    } finally {
      setLoading(false);
    }
  }

  const canRetry =
    payload.available_actions.includes("retry") ||
    payload.available_actions.includes("retry_with_model");
  const canApprove = payload.available_actions.includes("approve");
  const canAbort   = payload.available_actions.includes("abort");
  const retryAction: CheckpointAction = needsModelPicker ? "retry_with_model" : "retry";
  const retryDisabled = loading || (needsModelPicker && !selectedModel);

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-amber-800 bg-amber-950/30 p-4">
      {/* Header */}
      <div className="flex items-center gap-2 flex-wrap">
        <span className="rounded px-2 py-0.5 text-xs font-semibold bg-amber-900 text-amber-200 border border-amber-700 uppercase tracking-wide">
          Checkpoint
        </span>
        <span className="text-sm font-medium text-foreground">
          {payload.role.replace(/_/g, " ")}
        </span>
        <span className="text-xs text-muted-foreground">
          — {checkpointLabel}
        </span>
      </div>

      {/* Context summary */}
      <p className="text-sm text-foreground/90">{payload.context_summary}</p>

      {/* Offending output (collapsed) */}
      {payload.offending_output && (
        <details className="text-xs">
          <summary className="cursor-pointer text-muted-foreground hover:text-foreground transition-colors">
            Show offending output
          </summary>
          <pre className="mt-2 rounded bg-muted p-2 overflow-auto max-h-48 whitespace-pre-wrap">
            {JSON.stringify(payload.offending_output, null, 2)}
          </pre>
        </details>
      )}

      {/* Downstream warning */}
      {hasDownstream && (
        <div className="flex items-start gap-2 rounded-md border border-amber-700/40 bg-amber-900/20 px-3 py-2 text-xs text-amber-300">
          <span className="shrink-0 mt-0.5">⚠</span>
          <span>
            This job has {payload.downstream_job_indexes.length} dependent
            {payload.downstream_job_indexes.length === 1 ? "" : "s"} (
            job {payload.downstream_job_indexes.join(", job ")}
            ). Retrying may make their outputs inconsistent with the new output.
          </span>
        </div>
      )}

      {/* Model picker for provider_exhausted */}
      {needsModelPicker && (
        <div className="flex flex-col gap-1">
          <p className="text-xs text-muted-foreground">
            Select a different model to retry with:
          </p>
          <Select
            value={isProviderConfigured(selectedModel) ? selectedModel : ""}
            onValueChange={(v) => { if (v) setSelectedModel(v); }}
          >
            <SelectTrigger className="w-full">
              <SelectValue placeholder="Select model…" />
            </SelectTrigger>
            <SelectContent>
              {MODEL_GROUPS.map((g) => {
                const providerId = g.label === "Anthropic" ? "anthropic" : g.label.toLowerCase();
                const provider = providerMap?.get(providerId);
                const isConfigured = provider?.is_configured ?? false;
                return (
                  <SelectGroup key={g.label}>
                    <SelectLabel>
                      {g.label}{isConfigured ? "" : " (not configured)"}
                    </SelectLabel>
                    {g.models.map((m) => (
                      <SelectItem key={m} value={m} disabled={!isConfigured}>{m}</SelectItem>
                    ))}
                  </SelectGroup>
                );
              })}
            </SelectContent>
          </Select>
        </div>
      )}

      {/* Actions */}
      <div className="flex flex-wrap gap-2 pt-1">
        {canRetry && (
          <Button
            onClick={() => handleAction(retryAction)}
            disabled={retryDisabled}
            variant="default"
            size="sm"
          >
            {loading ? "Working…" : needsModelPicker ? "Retry with selected model" : "Retry"}
          </Button>
        )}
        {canApprove && (
          <Button
            onClick={() => handleAction("approve")}
            disabled={loading}
            variant="outline"
            size="sm"
          >
            {loading ? "Working…" : "Approve & continue"}
          </Button>
        )}
        {canAbort && (
          <Button
            onClick={() => handleAction("abort")}
            disabled={loading}
            variant="destructive"
            size="sm"
          >
            {loading ? "Working…" : "Abort run"}
          </Button>
        )}
      </div>
    </div>
  );
}
