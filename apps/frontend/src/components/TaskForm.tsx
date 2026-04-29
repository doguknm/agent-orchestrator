"use client";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { createRun } from "@/lib/api";
import { CreateRunRequest, PreferredProvider } from "@/lib/types";
import { useProviders } from "@/lib/useProviders";
import { MODEL_GROUPS } from "@/lib/models";

const PM_MODELS = MODEL_GROUPS.flatMap((g) => g.models);
const ALL_MODELS = PM_MODELS;

const AGENTS: { role: string; label: string; description: string; defaultProvider: string; defaultModel: string }[] = [
  {
    role: "solution_designer",
    label: "Solution Designer",
    description: "Architecture & API contracts — always runs first",
    defaultProvider: "openai",
    defaultModel: "openai/gpt-4o",
  },
  {
    role: "database_architect",
    label: "Database Architect",
    description: "Schema, indexes, migration strategy",
    defaultProvider: "gemini",
    defaultModel: "gemini/gemini-2.5-pro",
  },
  {
    role: "backend_developer",
    label: "Backend Developer",
    description: "FastAPI routes, services, Python packages",
    defaultProvider: "gemini",
    defaultModel: "gemini/gemini-2.5-pro",
  },
  {
    role: "frontend_developer",
    label: "Frontend Developer",
    description: "Next.js components, pages, hooks",
    defaultProvider: "gemini",
    defaultModel: "gemini/gemini-2.5-pro",
  },
  {
    role: "tester",
    label: "Tester",
    description: "Unit & integration test suites",
    defaultProvider: "gemini",
    defaultModel: "gemini/gemini-2.0-flash",
  },
  {
    role: "reviewer_backend",
    label: "Reviewer — Backend",
    description: "Code quality & security review",
    defaultProvider: "openai",
    defaultModel: "openai/gpt-4o",
  },
  {
    role: "reviewer_frontend",
    label: "Reviewer — Frontend",
    description: "Frontend code & accessibility review",
    defaultProvider: "openai",
    defaultModel: "openai/gpt-4o-mini",
  },
  {
    role: "debugger",
    label: "Debugger",
    description: "Fixes failing tests (added when needed)",
    defaultProvider: "gemini",
    defaultModel: "gemini/gemini-2.5-pro",
  },
  {
    role: "devops",
    label: "DevOps",
    description: "Docker, K8s manifests, CI/CD pipeline",
    defaultProvider: "openai",
    defaultModel: "openai/gpt-4o-mini",
  },
];

function defaultAgentModels(): Record<string, string> {
  return Object.fromEntries(AGENTS.map((a) => [a.role, a.defaultModel]));
}

function defaultAgentProviders(): Record<string, string> {
    return Object.fromEntries(AGENTS.map((a) => [a.role, a.defaultProvider]));
}

// Change 3: role-aware defaults for new providers, defined outside the component
const PROVIDER_ROLE_DEFAULTS: Record<string, Record<string, string>> = {
  deepseek: {
    planner:           "deepseek/deepseek-reasoner",
    project_manager:   "deepseek/deepseek-reasoner",
    solution_designer: "deepseek/deepseek-reasoner",
    reviewer_backend:  "deepseek/deepseek-v4-pro",
    reviewer_frontend: "deepseek/deepseek-v4-pro",
  },
  "ollama-cloud": {
    planner:           "ollama-cloud/kimi-k2-thinking",
    project_manager:   "ollama-cloud/kimi-k2-thinking",
    solution_designer: "ollama-cloud/kimi-k2-thinking",
    reviewer_backend:  "ollama-cloud/mistral-large-3",
    reviewer_frontend: "ollama-cloud/mistral-large-3",
  },
};

// Fix 1: Move label to provider ID mapping to module scope
const LABEL_TO_PROVIDER_ID: Record<string, string> = {
  "OpenAI": "openai",
  "Gemini": "gemini",
  "Anthropic": "anthropic",
  "Local (Ollama)": "local",
  "DeepSeek": "deepseek",
  "Ollama Cloud": "ollama-cloud",
};

// Fix 2: Provider display names for auto-route buttons
const PROVIDER_DISPLAY_NAMES: Record<string, string> = {
  openai: "OpenAI",
  gemini: "Gemini",
  anthropic: "Anthropic",
  local: "Local",
  deepseek: "DeepSeek",
  "ollama-cloud": "Ollama Cloud",
};

interface Props {
  onRunCreated: (runId: string) => void;
}

export function TaskForm({ onRunCreated }: Props) {
  const { providers } = useProviders();
  const [taskDescription, setTaskDescription] = useState("");
  const [pmModel, setPmModel] = useState("openai/gpt-4o-mini");
  const [brainstorm, setBrainstorm] = useState(false);
  const [routingMode, setRoutingMode] = useState<"manual" | "auto_route">("manual");
  const [agentModels, setAgentModels] = useState<Record<string, string>>(defaultAgentModels);
  const [agentProviders, setAgentProviders] = useState<Record<string, string>>(defaultAgentProviders());
  const [preferredProvider, setPreferredProvider] = useState<PreferredProvider>(null);
  const [loading, setLoading] = useState(false);

  const providerMap = providers ? new Map(providers.map(p => [p.id, p])) : null;

  function isProviderConfigured(modelId: string): boolean {
    const prefix = modelId.split("/")[0];
    // claude-* models belong to "anthropic"
    const providerId = prefix.startsWith("claude-") ? "anthropic" : prefix;
    return providerMap?.get(providerId)?.is_configured ?? false;
  }

  const selectedPmModelInfo = providers?.flatMap(p => p.models).find(m => m.id === pmModel);
  const showBrainstormWarning = brainstorm && selectedPmModelInfo && !selectedPmModelInfo.supports_brainstorm;

  // Change 3: role-aware handleProviderChange
  function handleProviderChange(role: string, providerId: string) {
    setAgentProviders(prev => ({ ...prev, [role]: providerId }));
    const roleDefaults = PROVIDER_ROLE_DEFAULTS[providerId];
    if (roleDefaults && role in roleDefaults) {
      setAgentModels(prev => ({ ...prev, [role]: roleDefaults[role] }));
    } else {
      const provider = providerMap?.get(providerId);
      if (provider && provider.models.length > 0) {
        const defaultModel = provider.models.sort((a, b) => b.cost_tier - a.cost_tier)[0].id;
        setAgentModels(prev => ({ ...prev, [role]: defaultModel }));
      }
    }
  }

  function setModelForRole(role: string, model: string) {
    setAgentModels((prev) => ({ ...prev, [role]: model }));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!taskDescription.trim()) return;
    setLoading(true);
    try {
      const run = await createRun({
        task_description: taskDescription,
        routing_mode: routingMode,
        pm_model: pmModel,
        brainstorm_enabled: brainstorm,
        preferred_provider: preferredProvider,
        agent_models: routingMode === "manual" ? agentModels : null,
      } satisfies CreateRunRequest);
      onRunCreated(run.id);
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-6 max-w-2xl mx-auto p-6">
      <div className="flex flex-col gap-2">
        <Label htmlFor="task">Task Description</Label>
        <Textarea
          id="task"
          placeholder="Describe your task..."
          rows={5}
          value={taskDescription}
          onChange={(e) => setTaskDescription(e.target.value)}
          required
        />
      </div>

      {/* PM section */}
      <div className="flex flex-col gap-4 rounded-lg border p-4">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Project Manager
        </h3>
        <div className="flex flex-col gap-2">
          <Label htmlFor="pm-model">Model</Label>
          <Select value={isProviderConfigured(pmModel) ? pmModel : ""}            onValueChange={(v) => {
                if (v) {
                  setPmModel(v);
                }
              }}>
            <SelectTrigger id="pm-model">
              <SelectValue placeholder="Select Model" />
            </SelectTrigger>
              <SelectContent>
                {/* Change 1: lookup map for provider ID — handles "Ollama Cloud" → "ollama-cloud" */}
                {MODEL_GROUPS.map((group) => {
                  const providerId = LABEL_TO_PROVIDER_ID[group.label] ?? group.label.toLowerCase();
                  const provider = providerMap?.get(providerId);
                  const isConfigured = provider?.is_configured ?? false;
                  return (
                    <SelectGroup key={group.label}>
                      <SelectLabel>
                        {group.label}{isConfigured ? '' : ' (not configured)'}
                      </SelectLabel>
                      {group.models.map((m) => (
                        <SelectItem key={m} value={m} disabled={!isConfigured}>
                          {m}
                        </SelectItem>
                      ))}
                    </SelectGroup>
                  );
                })}
              </SelectContent>
            </Select>
            {showBrainstormWarning && (
                <p className="text-xs text-amber-500 mt-1">
                    Warning: The selected model may not be suitable for multi-turn brainstorming. Consider a more powerful model.
                </p>
            )}
        </div>
        <div className="flex items-center gap-2">
          <Checkbox
            id="brainstorm"
            checked={brainstorm}
            onCheckedChange={(v) => setBrainstorm(!!v)}
          />
          <Label htmlFor="brainstorm">Brainstorm with PM before starting</Label>
        </div>
      </div>

      {/* Routing toggle */}
      <div className="flex flex-col gap-3">
        <Label>Routing Mode</Label>
        <div className="flex gap-2">
          <Button
            type="button"
            variant={routingMode === "manual" ? "default" : "outline"}
            onClick={() => { setRoutingMode("manual"); setPreferredProvider(null); }}
          >
            Manual
          </Button>
          <Button
            type="button"
            variant={routingMode === "auto_route" ? "default" : "outline"}
            onClick={() => setRoutingMode("auto_route")}
          >
            Auto-Route
          </Button>
        </div>
      </div>

      {/* Agent model config — Manual only */}
      {routingMode === "manual" ? (
        <div className="flex flex-col gap-3 rounded-lg border p-4">
          <div>
            <h3 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
              Agent Models
            </h3>
            <p className="text-xs text-muted-foreground mt-1">
              Choose which model each agent uses. The Planner will assign these to the jobs it creates.
            </p>
          </div>
          <div className="flex flex-col gap-3">
            {AGENTS.map((agent) => {
              const agentProviderConfigured = providerMap?.get(agentProviders[agent.role])?.is_configured ?? false;
              return (
              <div
                key={agent.role}
                className="grid grid-cols-[1fr_auto_auto] items-center gap-2 rounded-md bg-muted/40 px-3 py-2"
              >
                <div className="min-w-0">
                  <p className="text-sm font-medium truncate">{agent.label}</p>
                  <p className="text-xs text-muted-foreground truncate">{agent.description}</p>
                </div>
                <Select
                  value={agentProviders[agent.role]}
                  onValueChange={(v) => { if (v) handleProviderChange(agent.role, v); }}
                >
                  <SelectTrigger className="w-[120px]">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {providers?.map((p) => (
                      <SelectItem key={p.id} value={p.id} disabled={!p.is_configured}>
                        {p.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <Select
                  value={agentProviderConfigured ? agentModels[agent.role] : ""}
                  onValueChange={(v) => { if (v) setModelForRole(agent.role, v); }}
                  disabled={!agentProviderConfigured}
                >
                  <SelectTrigger className="w-[200px]">
                    <SelectValue placeholder="Select Model" />
                  </SelectTrigger>
                  <SelectContent>
                    {providerMap?.get(agentProviders[agent.role])?.models.map((m) => (
                      <SelectItem key={m.id} value={m.id}>
                        {m.display_name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            )})}
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-3 rounded-lg border p-4">
            <div>
              <h3 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
                Provider Preference
              </h3>
              <p className="text-xs text-muted-foreground mt-1">
                Force all agents to use a single provider, or leave on Auto to let the routing
                config assign the best model per role.
              </p>
            </div>
            <div className="flex gap-2 flex-wrap">
              {/* Change 2: include deepseek and ollama-cloud in auto-route provider buttons */}
              {([null, "openai", "gemini", "anthropic", "local", "deepseek", "ollama-cloud"] as const).map((p) => {
                const isConfigured = p === null || (providerMap?.get(p)?.is_configured ?? false);
                return (
                    <Button
                        key={p ?? "auto"}
                        type="button"
                        variant={preferredProvider === p ? "default" : "outline"}
                        onClick={() => setPreferredProvider(p)}
                        disabled={!isConfigured}
                        title={!isConfigured ? `${p} is not configured` : undefined}
                    >
                        {p === null ? "Auto" : PROVIDER_DISPLAY_NAMES[p] ?? (p.charAt(0).toUpperCase() + p.slice(1))}
                    </Button>
                );
              })}
            </div>
          </div>
          <div className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground">
            <span className="font-medium text-foreground">Auto-Route</span> — the Planner will analyse
            the task complexity and assign the most cost-effective model to each agent after the
            analysis step. No manual selection needed.
          </div>
        </div>
      )}

      <Button type="submit" disabled={loading}>
        {loading ? "Starting…" : "Start Task"}
      </Button>
    </form>
  );
}
