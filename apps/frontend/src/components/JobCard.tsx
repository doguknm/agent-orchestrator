import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Job, JobStatus } from "@/lib/types";

const STATUS_COLOR: Record<JobStatus, string> = {
  pending:   "bg-slate-500",
  ready:     "bg-blue-500",
  running:   "bg-yellow-500 animate-pulse",
  completed: "bg-green-500",
  failed:    "bg-red-500",
};

interface Props {
  job: Job;
  tokens: string;
}

export function JobCard({ job, tokens }: Props) {
  return (
    <Card className="w-full">
      <CardHeader className="flex flex-row items-center gap-3 pb-2">
        <span className={`h-3 w-3 rounded-full ${STATUS_COLOR[job.status]}`} />
        <span className="font-semibold">{job.role}</span>
        <span className="text-xs text-muted-foreground">{job.model}</span>
        <Badge variant="outline" className="ml-auto text-xs">{job.status}</Badge>
      </CardHeader>
      <CardContent>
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
    </Card>
  );
}
