"use client";
import { ExternalLink } from "lucide-react";

export function TokenHistory() {
  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-semibold">Token Analytics</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Token usage history and analytics are now managed by the standalone Token Inspector service.
        </p>
      </div>
      <div className="rounded-md bg-muted/40 px-4 py-4">
        <a
          href="http://localhost:8100"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-2 text-sm font-medium text-primary hover:underline"
        >
          Open Token Inspector Dashboard
          <ExternalLink size={14} />
        </a>
      </div>
    </div>
  );
}
