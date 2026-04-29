"use client";

import { useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import { getRuns } from "@/lib/api";
import type { RunSummary } from "@/lib/types";

function StatusDot({ status }: { status: string }) {
  if (status === "running") {
    return <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse flex-shrink-0" />;
  }
  if (status === "awaiting_human_input" || status === "awaiting_approval" || status === "awaiting_checkpoint") {
    return <span className="w-2 h-2 rounded-full bg-amber-500 animate-pulse flex-shrink-0" />;
  }
  if (status === "completed") {
    return <span className="w-2 h-2 rounded-full bg-gray-500 flex-shrink-0" />;
  }
  if (status === "failed") {
    return <span className="w-2 h-2 rounded-full bg-red-500 flex-shrink-0" />;
  }
  // pending or unknown
  return <span className="w-2 h-2 rounded-full bg-yellow-500 flex-shrink-0" />;
}

function truncate(text: string): string {
  return text.length > 50 ? text.slice(0, 50) + "…" : text;
}

export default function RunSidebar() {
  const router = useRouter();
  const pathname = usePathname();
  const [runs, setRuns] = useState<RunSummary[]>([]);

  const activeRunId = pathname.startsWith("/runs/") ? pathname.split("/")[2] : null;

  useEffect(() => {
    getRuns().then(setRuns).catch(() => {});
    const interval = setInterval(() => {
      getRuns().then(setRuns).catch(() => {});
    }, 10_000);
    return () => clearInterval(interval);
  }, []);

  return (
    <aside className="w-[220px] flex-shrink-0 border-r border-border flex flex-col sticky top-12 h-[calc(100vh-3rem)] overflow-hidden">
      <div className="p-3 border-b border-border flex-shrink-0">
        <button
          onClick={() => router.push("/")}
          className="w-full text-xs font-medium bg-primary text-primary-foreground rounded px-3 py-2 hover:bg-primary/90 transition-colors"
        >
          + New Task
        </button>
      </div>
      <div className="flex-1 overflow-y-auto">
        {runs.length === 0 && (
          <p className="text-xs text-muted-foreground p-3">No runs yet</p>
        )}
        {runs.map((run) => (
          <button
            key={run.id}
            onClick={() => router.push(`/runs/${run.id}`)}
            className={`w-full flex items-center gap-2 px-3 py-2 text-left hover:bg-accent transition-colors ${
              run.id === activeRunId ? "bg-accent" : ""
            }`}
          >
            <StatusDot status={run.status} />
            <span className="text-xs text-foreground leading-tight min-w-0 overflow-hidden text-ellipsis whitespace-nowrap">
              {truncate(run.task_description)}
            </span>
          </button>
        ))}
      </div>
    </aside>
  );
}
