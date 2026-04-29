"use client";
import { useEffect, useRef } from "react";
import { SSEEventType } from "@/lib/types";

const SSE_EVENTS: SSEEventType[] = [
  "run_started", "job_started", "job_token", "job_completed",
  "job_failed", "human_input_required", "checkpoint_required",
  "run_completed", "run_failed",
  "planner_review", "job_provider_fallback", "job_token_warning",
];

interface Props {
  runId: string;
  onEvent: (type: SSEEventType, payload: Record<string, unknown>) => void;
}

export function SSEStream({ runId, onEvent }: Props) {
  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    const es = new EventSource(
      `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/runs/${runId}/stream`
    );
    esRef.current = es;

    SSE_EVENTS.forEach((type) => {
      es.addEventListener(type, (e: MessageEvent) => {
        try {
          onEvent(type, JSON.parse(e.data));
        } catch {}
      });
    });

    return () => { es.close(); };
  }, [runId, onEvent]);

  return null;
}
