"use client";
import { useState, useEffect } from "react";
import { getUnknownModels } from "@/lib/api";
import { UnknownModelStat } from "@/lib/types";

export function UnknownModelsTab() {
  const [models, setModels] = useState<UnknownModelStat[] | null>(null);

  useEffect(() => {
    getUnknownModels().then((data) => {
      const sorted = [...data].sort((a, b) => b.total_requests - a.total_requests);
      setModels(sorted);
    });
  }, []);

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-semibold">Unknown Models</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Model strings requested by clients that did not match any known provider/model. Use this to discover misconfigured clients or new models worth adding.
        </p>
      </div>

      <div className="rounded-lg border border-border overflow-hidden">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-border bg-muted/50">
              {["Model", "Requests", "Clients", "Last Seen"].map((h) => (
                <th key={h} className="text-left px-3 py-2 font-semibold text-muted-foreground whitespace-nowrap">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {models === null ? (
              <tr>
                <td colSpan={4} className="px-3 py-6 text-center text-muted-foreground">
                  Loading…
                </td>
              </tr>
            ) : models.length === 0 ? (
              <tr>
                <td colSpan={4} className="px-3 py-6 text-center text-muted-foreground">
                  No unknown models recorded yet.
                </td>
              </tr>
            ) : (
              models.map((m) => (
                <tr key={m.model_string} className="border-b border-border last:border-0 hover:bg-muted/30 transition-colors">
                  <td className="px-3 py-2 font-mono text-foreground/80">{m.model_string}</td>
                  <td className="px-3 py-2 tabular-nums">{m.total_requests}</td>
                  <td className="px-3 py-2 text-foreground/80">{m.clients.join(", ")}</td>
                  <td className="px-3 py-2 text-foreground/60 whitespace-nowrap">
                    {new Date(m.last_seen).toLocaleString()}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
