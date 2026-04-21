import { CreateRunRequest, Job, Run } from "./types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function createRun(req: CreateRunRequest): Promise<Run> {
  const res = await fetch(`${BASE}/runs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) throw new Error(`createRun failed: ${res.status}`);
  return res.json();
}

export async function getRun(runId: string): Promise<Run> {
  const res = await fetch(`${BASE}/runs/${runId}`);
  if (!res.ok) throw new Error(`getRun failed: ${res.status}`);
  return res.json();
}

export async function getJobs(runId: string): Promise<Job[]> {
  const res = await fetch(`${BASE}/runs/${runId}/jobs`);
  if (!res.ok) throw new Error(`getJobs failed: ${res.status}`);
  return res.json();
}

export async function sendHumanInput(runId: string, response: string): Promise<void> {
  await fetch(`${BASE}/runs/${runId}/human_input`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ response }),
  });
}

export function openSSEStream(runId: string): EventSource {
  return new EventSource(`${BASE}/runs/${runId}/stream`);
}
