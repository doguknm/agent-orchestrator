"use client";
import { useCallback, useEffect, useState } from "react";
import { Job, SSEEventType } from "@/lib/types";
import { getJobs, sendHumanInput } from "@/lib/api";
import { JobCard } from "./JobCard";
import { SSEStream } from "./SSEStream";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface Props {
  runId: string;
}

export function RunView({ runId }: Props) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [tokensByJob, setTokensByJob] = useState<Record<string, string>>({});
  const [humanInputNeeded, setHumanInputNeeded] = useState(false);
  const [humanInputValue, setHumanInputValue] = useState("");
  const [runFailed, setRunFailed] = useState<string | null>(null);

  useEffect(() => {
    getJobs(runId).then(setJobs);
  }, [runId]);

  const handleSSEEvent = useCallback(
    (type: SSEEventType, payload: Record<string, unknown>) => {
      if (type === "job_token") {
        const jobId = payload.job_id as string;
        const token = payload.token as string;
        setTokensByJob((prev) => ({ ...prev, [jobId]: (prev[jobId] ?? "") + token }));
      }
      if (type === "job_completed" || type === "job_started" || type === "job_failed") {
        getJobs(runId).then(setJobs);
      }
      if (type === "human_input_required") {
        setHumanInputNeeded(true);
      }
      if (type === "run_failed") {
        setRunFailed((payload.error as string) ?? "Run failed");
      }
    },
    [runId]
  );

  async function submitHumanInput() {
    await sendHumanInput(runId, humanInputValue);
    setHumanInputNeeded(false);
    setHumanInputValue("");
  }

  return (
    <div className="max-w-2xl mx-auto p-6 flex flex-col gap-4">
      <SSEStream runId={runId} onEvent={handleSSEEvent} />

      {runFailed && (
        <div className="rounded-lg bg-red-950 border border-red-800 p-4 text-red-200 text-sm">
          {runFailed}
        </div>
      )}

      {humanInputNeeded && (
        <div className="rounded-lg border p-4 flex flex-col gap-2">
          <p className="text-sm font-medium">The PM agent needs your input:</p>
          <Input
            value={humanInputValue}
            onChange={(e) => setHumanInputValue(e.target.value)}
            placeholder="Your response..."
          />
          <Button onClick={submitHumanInput} size="sm">Send</Button>
        </div>
      )}

      {jobs.map((job) => (
        <JobCard key={job.id} job={job} tokens={tokensByJob[job.id] ?? ""} />
      ))}
    </div>
  );
}
