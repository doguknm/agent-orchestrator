"use client";
import { useState, useEffect } from "react";
import { getTokenLimits, saveTokenLimit } from "@/lib/api";
import { TokenLimit } from "@/lib/types";
import { useProviders } from "@/lib/useProviders";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Loader2, CheckCircle2, AlertCircle } from "lucide-react";

export function TokenLimits() {
  const { providers } = useProviders();
  const [limits, setLimits] = useState<Record<string, number | null>>({});
  const [saving, setSaving] = useState<Record<string, boolean>>({});
  const [saved, setSaved] = useState<Record<string, boolean>>({});

  useEffect(() => {
    getTokenLimits().then((data) => {
      const limitsMap = Object.fromEntries(data.map(l => [l.model, l.max_tokens]));
      setLimits(limitsMap);
    });
  }, []);

  const handleSave = async (model: string) => {
    setSaving(prev => ({ ...prev, [model]: true }));
    await saveTokenLimit(model, limits[model] ?? null);
    setSaving(prev => ({ ...prev, [model]: false }));
    setSaved(prev => ({ ...prev, [model]: true }));
    setTimeout(() => setSaved(prev => ({ ...prev, [model]: false })), 3000);
  };

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-semibold">Model Token Limits</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Set a maximum token limit for each model. The dispatcher will warn (but not block) if a job's estimated tokens exceed this limit. Leave empty to use the model's default maximum.
        </p>
      </div>
      <div className="flex flex-col gap-3">
        {providers?.flatMap(p => p.models).map(model => (
          <div key={model.id} className="grid grid-cols-[1fr_auto_auto] items-center gap-4 rounded-md bg-muted/40 px-3 py-2">
            <div>
              <p className="text-sm font-medium">{model.display_name}</p>
              <p className="text-xs text-muted-foreground">Default limit: {model.output_limit} tokens</p>
            </div>
            <Input
              type="number"
              placeholder="No limit"
              value={limits[model.id] ?? ""}
              onChange={(e) => setLimits(prev => ({ ...prev, [model.id]: e.target.value ? parseInt(e.target.value) : null }))}
              className="w-40"
            />
            <Button onClick={() => handleSave(model.id)} disabled={saving[model.id]} size="sm">
              {saving[model.id] ? <Loader2 size={14} className="animate-spin" /> : saved[model.id] ? <CheckCircle2 size={14} /> : "Save"}
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}
