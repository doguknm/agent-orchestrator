"use client";
import { useState } from "react";
import { SubtaskSuggestion, TokenBudgetReport } from "@/lib/types";
import { approveRun } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectGroup, SelectItem, SelectLabel, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useProviders } from "@/lib/useProviders";
import { MODEL_GROUPS } from "@/lib/models";

interface Props {
  runId: string;
  subtasks: SubtaskSuggestion[];
  tokenBudgetReport: TokenBudgetReport | null;
  onApproved: () => void;
}

const CONFIDENCE_STYLES: Record<string, string> = {
  high:   "bg-green-950 text-green-300 border border-green-800",
  medium: "bg-yellow-950 text-yellow-300 border border-yellow-800",
  low:    "bg-red-950 text-red-300 border border-red-800",
};

export function PlannerReview({ runId, subtasks, tokenBudgetReport, onApproved }: Props) {
  const { providers } = useProviders();
  const [models, setModels] = useState<Record<string, string>>(
    Object.fromEntries(subtasks.map((s) => [s.role, s.suggested_model]))
  );
  const [loading, setLoading] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(false);

  const providerMap = providers ? new Map(providers.map(p => [p.id, p])) : null;

  // Build a lookup from job index → per_job budget entry
  const budgetByIndex = tokenBudgetReport
    ? new Map(tokenBudgetReport.per_job.map((j) => [j.index, j]))
    : null;

  // Build a set of job indexes that have warnings
  const warnedIndexes = tokenBudgetReport
    ? new Set(tokenBudgetReport.warnings.map((w) => w.index))
    : new Set<number>();

  function isProviderConfigured(modelId: string): boolean {
    const prefix = modelId.split("/")[0];
    const providerId = prefix.startsWith("claude-") ? "anthropic" : prefix;
    return providerMap?.get(providerId)?.is_configured ?? false;
  }

  async function handleApprove() {
    setLoading(true);
    try {
      await approveRun(runId, models);
      onApproved();
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col gap-4 rounded-lg border p-4">
      {/* Header */}
      <div>
        <h3 className="font-semibold">Planner Suggestion — Review Before Running</h3>
        <p className="text-sm text-muted-foreground mt-1">
          The planner has analysed your task. Review the suggested agents and models, then confirm to start execution.
        </p>
      </div>

      {/* Token budget summary */}
      {tokenBudgetReport ? (
        <div className="flex items-center gap-3 rounded-md bg-muted/40 px-3 py-2 text-sm">
          <span className="text-muted-foreground">Total estimated tokens:</span>
          <span className="font-medium tabular-nums">
            {tokenBudgetReport.total_estimated_tokens.toLocaleString()}
          </span>
          <span
            className={`rounded px-1.5 py-0.5 text-xs font-medium capitalize ${
              CONFIDENCE_STYLES[tokenBudgetReport.confidence] ?? ""
            }`}
          >
            {tokenBudgetReport.confidence} confidence
          </span>
        </div>
      ) : tokenBudgetReport === null ? (
        <p className="text-xs text-muted-foreground rounded-md bg-muted/40 px-3 py-2">
          Token inspector unavailable — proceeding without budget report.
        </p>
      ) : null}

      {/* Subtask rows */}
      <div className="flex flex-col gap-2">
        {subtasks.map((s) => {
          const budget = budgetByIndex?.get(s.index);
          const hasWarning = warnedIndexes.has(s.index);
          return (
            <div
              key={s.index}
              className="grid grid-cols-[1fr_auto] items-start gap-4 rounded-md bg-muted/40 px-3 py-2"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-sm font-medium">{s.role.replace(/_/g, " ")}</span>
                  {s.complexity && (
                    <span className="text-xs text-muted-foreground">
                      complexity {s.complexity}
                    </span>
                  )}
                  {budget && (
                    <span className="text-xs text-muted-foreground">
                      · inspector ~{budget.inspector_estimate.toLocaleString()} tokens
                      {" "}
                      <span className="opacity-60">
                        ({budget.source}
                        {budget.source === "historical" && budget.data_points
                          ? `, ${budget.data_points} pts`
                          : ""}
                        )
                      </span>
                    </span>
                  )}
                  {!budget && s.estimated_tokens && (
                    <span className="text-xs text-muted-foreground">
                      · ~{s.estimated_tokens.toLocaleString()} tokens
                    </span>
                  )}
                  {hasWarning && (
                    <span className="rounded px-1.5 py-0.5 text-xs font-medium bg-red-950 text-red-300 border border-red-800">
                      exceeds limit
                    </span>
                  )}
                </div>
                <p className="text-xs text-muted-foreground mt-0.5 line-clamp-2">{s.description}</p>
                {s.depends_on.length > 0 && (
                  <p className="text-xs text-muted-foreground mt-0.5">
                    depends on: {s.depends_on.join(", ")}
                  </p>
                )}
              </div>
              <Select
                value={isProviderConfigured(models[s.role]) ? models[s.role] : ""}
                onValueChange={(v) => {
                  if (v) setModels((p) => ({ ...p, [s.role]: v }));
                }}
              >
                <SelectTrigger className="w-[220px]">
                  <SelectValue placeholder="Select Model" />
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
          );
        })}
      </div>

      {/* Warnings section */}
      {tokenBudgetReport && tokenBudgetReport.warnings.length > 0 && (
        <div className="rounded-md bg-red-950/50 border border-red-800 px-3 py-2 flex flex-col gap-1">
          <p className="text-xs font-medium text-red-300">Token limit warnings</p>
          {tokenBudgetReport.warnings.map((w) => (
            <p key={w.index} className="text-xs text-red-200">
              <span className="font-medium">{w.role.replace(/_/g, " ")}:</span> {w.issue}
            </p>
          ))}
        </div>
      )}

      {/* Routing suggestions */}
      {tokenBudgetReport?.routing_suggestions && tokenBudgetReport.routing_suggestions.length > 0 && (
        <div className="rounded-md border border-border px-3 py-2 flex flex-col gap-1">
          <button
            className="flex items-center justify-between w-full text-xs font-medium text-muted-foreground hover:text-foreground transition-colors"
            onClick={() => setShowSuggestions((v) => !v)}
          >
            <span>Routing Suggestions ({tokenBudgetReport.routing_suggestions.length})</span>
            <span>{showSuggestions ? "▲" : "▼"}</span>
          </button>
          {showSuggestions && (
            <div className="flex flex-col gap-1 mt-1">
              {tokenBudgetReport.routing_suggestions.map((s, i) => (
                <div key={i} className="flex items-center gap-2 flex-wrap text-xs">
                  <span className="rounded px-1.5 py-0.5 bg-muted font-medium">
                    {s.role.replace(/_/g, " ")}
                  </span>
                  <span className="text-muted-foreground">C{s.complexity}</span>
                  <span className="font-mono text-muted-foreground">{s.most_used_model}</span>
                  <span className="text-muted-foreground">→</span>
                  <span className="font-mono">{s.recommended_model}</span>
                  <span className="rounded px-1.5 py-0.5 bg-green-950 text-green-300 border border-green-800 font-medium">
                    saves ~{s.estimated_savings_pct}%
                  </span>
                  <span className="text-muted-foreground">({s.data_points} pts)</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <Button onClick={handleApprove} disabled={loading}>
        {loading ? "Starting…" : "Confirm & Start Execution"}
      </Button>
    </div>
  );
}
