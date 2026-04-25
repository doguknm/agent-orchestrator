import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Job, JobStatus, STOPPABLE_ROLES } from "@/lib/types";
import { stopJob } from "@/lib/api";

const STATUS_COLOR: Record<JobStatus, string> = {
  pending:    "bg-slate-500",
  ready:      "bg-blue-500",
  running:    "bg-yellow-500 animate-pulse",
  completed:  "bg-green-500",
  failed:     "bg-red-500",
  superseded: "bg-slate-600",
  cancelled:  "bg-slate-600",
};

interface Props {
  job: Job;
  runId: string;
  tokens: string;
  fallbackMessage?: string;
  warningMessage?: string;
  onRefresh?: () => void;
}

export function JobCard({ job, runId, tokens, fallbackMessage, warningMessage, onRefresh }: Props) {
  const isSuperseded = job.status === "superseded";
  const [stopping, setStopping] = useState(false);

  const canStop = STOPPABLE_ROLES.has(job.role) && job.status === "running";
  const canIntercept = STOPPABLE_ROLES.has(job.role) && (job.status === "pending" || job.status === "ready");

  async function handleStop() {
    setStopping(true);
    try {
      await stopJob(runId, job.index);
      onRefresh?.();
    } finally {
      setStopping(false);
    }
  }

  return (
    <Card className={`w-full ${isSuperseded ? "opacity-50" : ""}`}>
      <CardHeader className="flex flex-row items-center gap-3 pb-2">
        <span className={`h-3 w-3 rounded-full flex-shrink-0 ${STATUS_COLOR[job.status]}`} />
        <span className={`font-semibold ${isSuperseded ? "line-through text-muted-foreground" : ""}`}>
          {job.role}
        </span>
        <div className="flex flex-col">
          <span className="text-xs text-muted-foreground">{job.model}</span>
          {fallbackMessage && <span className="text-xs text-amber-500">{fallbackMessage}</span>}
          {isSuperseded && job.superseded_by && (
            <span className="text-xs text-muted-foreground">superseded — retried</span>
          )}
        </div>
        <div className="ml-auto flex items-center gap-2">
          {canStop && (
            <Button
              size="sm"
              variant="ghost"
              disabled={stopping}
              onClick={handleStop}
              className="h-6 px-2 text-xs text-red-400 hover:text-red-300 hover:bg-red-500/10 border border-red-500/30"
            >
              {stopping ? "Stopping…" : "Stop"}
            </Button>
          )}
          {canIntercept && (
            <Button
              size="sm"
              variant="ghost"
              disabled={stopping}
              onClick={handleStop}
              className="h-6 px-2 text-xs text-amber-400 hover:text-amber-300 hover:bg-amber-500/10 border border-amber-500/30"
            >
              {stopping ? "Intercepting…" : "Intercept"}
            </Button>
          )}
          <Badge
            variant="outline"
            className={`text-xs ${isSuperseded ? "text-muted-foreground" : ""}`}
          >
            {job.status}
          </Badge>
        </div>
      </CardHeader>
      {!isSuperseded && (
        <CardContent>
          {warningMessage && (
            <div className="flex items-start gap-2 mb-3 rounded-md border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-400">
              <span className="shrink-0 mt-0.5">⚠</span>
              <span>{warningMessage}</span>
            </div>
          )}
          <p className="text-sm text-muted-foreground mb-2">{job.description}</p>
          {job.status === "running" && tokens && (
            <pre className="text-xs bg-muted rounded p-2 overflow-auto max-h-48 whitespace-pre-wrap">
              {tokens}
            </pre>
          )}
          {job.status === "completed" && job.output && (
            <details className="text-xs">
              <summary className="cursor-pointer text-muted-foreground">View output</summary>
              <pre className="bg-muted rounded p-2 mt-1 overflow-auto max-h-64">
                {JSON.stringify(job.output, null, 2)}
              </pre>
            </details>
          )}
        </CardContent>
      )}
    </Card>
  );
}
