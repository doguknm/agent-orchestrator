"use client";
import { useEffect, useState } from "react";
import { Eye, EyeOff, CheckCircle2, AlertCircle, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { getApiKeyStatus, saveApiKey } from "@/lib/api";
import { ApiKeyStatus } from "@/lib/types";

const PROVIDER_META: Record<string, { name: string; description: string; isUrl?: boolean }> = {
  anthropic: {
    name: "Anthropic",
    description: "Required for claude-* models (claude-sonnet-4-6, claude-haiku-4-5)",
  },
  openai: {
    name: "OpenAI",
    description: "Required for openai/* models (gpt-4o, gpt-4o-mini)",
  },
  gemini: {
    name: "Google Gemini",
    description: "Required for gemini/* models (gemini-2.5-pro, gemini-2.0-flash)",
  },
  ollama: {
    name: "Ollama (Local)",
    description: "Base URL for local Ollama instance. Default: http://localhost:11434",
    isUrl: true,
  },
  deepseek: {
    name: "DeepSeek",
    description: "Required for deepseek/* models (deepseek-v4-pro, deepseek-v4-flash, deepseek-reasoner)",
  },
  "ollama-cloud": {
    name: "Ollama Cloud",
    description: "Required for ollama-cloud/* models (kimi-k2-thinking, qwen3-coder, mistral-large-3)",
  },
};

interface CardState {
  inputValue: string;
  showValue: boolean;
  saving: boolean;
  saved: boolean;
  error: string | null;
}

function defaultCardState(): CardState {
  return { inputValue: "", showValue: false, saving: false, saved: false, error: null };
}

export function ProviderApiKeys() {
  const [statuses, setStatuses] = useState<ApiKeyStatus[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [cards, setCards] = useState<Record<string, CardState>>({});

  useEffect(() => {
    getApiKeyStatus()
      .then((data) => {
        setStatuses(data);
        const initial: Record<string, CardState> = {};
        data.forEach((s) => { initial[s.provider_id] = defaultCardState(); });
        setCards(initial);
      })
      .catch((e) => setLoadError(e.message));
  }, []);

  function updateCard(providerId: string, patch: Partial<CardState>) {
    setCards((prev) => ({ ...prev, [providerId]: { ...prev[providerId], ...patch } }));
  }

  async function handleSave(providerId: string) {
    const card = cards[providerId];
    updateCard(providerId, { saving: true, saved: false, error: null });
    try {
      await saveApiKey(providerId, card.inputValue.trim());
      // Refresh status
      const fresh = await getApiKeyStatus();
      setStatuses(fresh);
      updateCard(providerId, { saving: false, saved: true, inputValue: "" });
      setTimeout(() => updateCard(providerId, { saved: false }), 3000);
    } catch (e: unknown) {
      updateCard(providerId, { saving: false, error: e instanceof Error ? e.message : "Save failed" });
    }
  }

  if (loadError) {
    return (
      <div className="flex items-center gap-2 text-destructive text-sm p-4 rounded-lg border border-destructive/30 bg-destructive/10">
        <AlertCircle size={16} />
        Failed to load settings: {loadError}
      </div>
    );
  }

  if (!statuses) {
    return (
      <div className="flex items-center gap-2 text-muted-foreground text-sm">
        <Loader2 size={16} className="animate-spin" />
        Loading…
      </div>
    );
  }

  const ordered = ["anthropic", "openai", "gemini", "ollama", "deepseek", "ollama-cloud"];
  const sortedStatuses = [...statuses].sort(
    (a, b) => ordered.indexOf(a.provider_id) - ordered.indexOf(b.provider_id)
  );

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-xl font-semibold">Provider API Keys</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Keys are stored in the database and take effect immediately — no restart required.
          Leave the field empty and click Save to remove an override and fall back to the{" "}
          <code className="text-xs bg-muted px-1 py-0.5 rounded">.env</code> value.
        </p>
      </div>

      {sortedStatuses.map((status) => {
        const meta = PROVIDER_META[status.provider_id];
        if (!meta) return null;
        const card = cards[status.provider_id] ?? defaultCardState();

        return (
          <div
            key={status.provider_id}
            className="rounded-lg border border-border bg-card p-5 flex flex-col gap-4"
          >
            {/* Header */}
            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium text-sm">{meta.name}</p>
                <p className="text-xs text-muted-foreground mt-0.5">{meta.description}</p>
              </div>
              <span
                className={[
                  "text-xs font-medium px-2 py-0.5 rounded-full",
                  status.is_set
                    ? "bg-emerald-500/15 text-emerald-400"
                    : "bg-muted text-muted-foreground",
                ].join(" ")}
              >
                {status.is_set ? "Configured" : "Not configured"}
              </span>
            </div>

            {/* Input row */}
            <div className="flex flex-col gap-2">
              <Label htmlFor={`key-${status.provider_id}`} className="text-xs text-muted-foreground">
                {meta.isUrl ? "Base URL" : "API Key"}
                {status.is_set && status.preview && (
                  <span className="ml-2 font-mono text-muted-foreground/60">{status.preview}</span>
                )}
              </Label>
              <div className="flex gap-2">
                <div className="relative flex-1">
                  <Input
                    id={`key-${status.provider_id}`}
                    type={meta.isUrl || card.showValue ? "text" : "password"}
                    value={card.inputValue}
                    onChange={(e) => updateCard(status.provider_id, { inputValue: e.target.value, saved: false, error: null })}
                    placeholder={
                      status.is_set
                        ? `Update ${meta.isUrl ? "URL" : "key"} (leave empty to keep current)`
                        : meta.isUrl
                        ? "http://localhost:11434"
                        : `Enter ${meta.name} API key…`
                    }
                    className="pr-10 font-mono text-sm"
                    onKeyDown={(e) => e.key === "Enter" && handleSave(status.provider_id)}
                  />
                  {!meta.isUrl && (
                    <button
                      type="button"
                      onClick={() => updateCard(status.provider_id, { showValue: !card.showValue })}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground transition-colors"
                      tabIndex={-1}
                    >
                      {card.showValue ? <EyeOff size={14} /> : <Eye size={14} />}
                    </button>
                  )}
                </div>
                <Button
                  onClick={() => handleSave(status.provider_id)}
                  disabled={card.saving}
                  size="sm"
                  className="shrink-0"
                >
                  {card.saving ? <Loader2 size={14} className="animate-spin" /> : "Save"}
                </Button>
              </div>

              {/* Feedback */}
              {card.saved && (
                <p className="flex items-center gap-1.5 text-xs text-emerald-400">
                  <CheckCircle2 size={13} /> Saved successfully
                </p>
              )}
              {card.error && (
                <p className="flex items-center gap-1.5 text-xs text-destructive">
                  <AlertCircle size={13} /> {card.error}
                </p>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
