import { ApiKeyStatus, CreateRunRequest, Job, ProviderInfo, Run, RunSummary, TokenHistoryEntry, TokenLimit, UnknownModelStat } from "./types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function getProviders(): Promise<ProviderInfo[]> {
    const res = await fetch(`${BASE}/providers`);
    if (!res.ok) throw new Error(`getProviders failed: ${res.status}`);
    const data = await res.json();
    return data.providers;
}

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

export async function sendHumanInput(runId: string, message: string): Promise<void> {
  await fetch(`${BASE}/runs/${runId}/human_input`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
}

export async function planRun(runId: string, message: string = ""): Promise<void> {
  await fetch(`${BASE}/runs/${runId}/plan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
}

export function openSSEStream(runId: string): EventSource {
  return new EventSource(`${BASE}/runs/${runId}/stream`);
}

export async function approveRun(
  runId: string,
  agentModels: Record<string, string>
): Promise<Run> {
  const res = await fetch(`${BASE}/runs/${runId}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ agent_models: agentModels }),
  });
  if (!res.ok) throw new Error(`approve failed: ${res.status}`);
  return res.json();
}

export async function getApiKeyStatus(): Promise<ApiKeyStatus[]> {
  const res = await fetch(`${BASE}/settings/api-keys`);
  if (!res.ok) throw new Error(`getApiKeyStatus failed: ${res.status}`);
  const data = await res.json();
  return data.api_keys;
}

export async function saveApiKey(provider_id: string, value: string): Promise<void> {
  const res = await fetch(`${BASE}/settings/api-keys`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ provider_id, value }),
  });
  if (!res.ok) throw new Error(`saveApiKey failed: ${res.status}`);
}

export async function getTokenLimits(): Promise<TokenLimit[]> {
    const res = await fetch(`${BASE}/token-inspector/limits`);
    if (!res.ok) throw new Error(`getTokenLimits failed: ${res.status}`);
    const data = await res.json();
    return data.limits;
}

export async function saveTokenLimit(model: string, max_tokens: number | null): Promise<void> {
    const res = await fetch(`${BASE}/token-inspector/limits`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model, max_tokens }),
    });
    if (!res.ok) throw new Error(`saveTokenLimit failed: ${res.status}`);
}

export async function getTokenHistory(): Promise<TokenHistoryEntry[]> {
    const res = await fetch(`${BASE}/token-inspector/history`);
    if (!res.ok) throw new Error(`getTokenHistory failed: ${res.status}`);
    const data = await res.json();
    return data.entries;
}

export async function getRuns(): Promise<RunSummary[]> {
  const res = await fetch(`${BASE}/runs`);
  if (!res.ok) throw new Error(`getRuns failed: ${res.status}`);
  return res.json();
}

export async function approveCheckpoint(runId: string, jobIndex: number): Promise<void> {
  const res = await fetch(`${BASE}/runs/${runId}/checkpoint/${jobIndex}/approve`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`approveCheckpoint failed: ${res.status}`);
}

export async function retryCheckpoint(runId: string, jobIndex: number, model?: string): Promise<void> {
  const res = await fetch(`${BASE}/runs/${runId}/checkpoint/${jobIndex}/retry`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model: model ?? null }),
  });
  if (!res.ok) throw new Error(`retryCheckpoint failed: ${res.status}`);
}

export async function abortCheckpoint(runId: string, jobIndex: number): Promise<void> {
  const res = await fetch(`${BASE}/runs/${runId}/checkpoint/${jobIndex}/abort`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`abortCheckpoint failed: ${res.status}`);
}

export async function deleteRun(runId: string): Promise<void> {
  const res = await fetch(`${BASE}/runs/${runId}`, { method: "DELETE" });
  if (!res.ok) throw new Error(`deleteRun failed: ${res.status}`);
}

export async function getSettings(): Promise<Record<string, string>> {
  const res = await fetch(`${BASE}/settings`);
  if (!res.ok) throw new Error(`getSettings failed: ${res.status}`);
  return res.json();
}

export async function saveSetting(key: string, value: string | null): Promise<void> {
  const res = await fetch(`${BASE}/settings`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ key, value }),
  });
  if (!res.ok) throw new Error(`saveSetting failed: ${res.status}`);
}

export async function getUnknownModels(): Promise<UnknownModelStat[]> {
  const res = await fetch(`${BASE}/unknown-models`);
  if (!res.ok) throw new Error(`getUnknownModels failed: ${res.status}`);
  const data = await res.json();
  return data.unknown_models;
}

export async function stopJob(runId: string, jobIndex: number, model?: string): Promise<void> {
  const res = await fetch(`${BASE}/runs/${runId}/jobs/${jobIndex}/stop`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model: model ?? null }),
  });
  if (!res.ok) throw new Error(`stopJob failed: ${res.status}`);
}
