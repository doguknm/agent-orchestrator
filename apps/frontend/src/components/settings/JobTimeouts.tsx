"use client";
import { useState, useEffect } from "react";
import { getSettings, saveSetting } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Loader2, CheckCircle2 } from "lucide-react";

const STOPPABLE_ROLES = [
  { key: "planner",           label: "Planner" },
  { key: "token_inspector",   label: "Token Inspector" },
  { key: "database_architect",label: "Database Architect" },
  { key: "backend_developer", label: "Backend Developer" },
  { key: "frontend_developer",label: "Frontend Developer" },
];

const DEFAULT_WARNING_SECONDS = 300;

export function JobTimeouts() {
  const [thresholds, setThresholds] = useState<Record<string, number>>({});
  const [saving, setSaving] = useState<Record<string, boolean>>({});
  const [saved, setSaved] = useState<Record<string, boolean>>({});

  useEffect(() => {
    getSettings().then((data) => {
      const parsed: Record<string, number> = {};
      for (const role of STOPPABLE_ROLES) {
        const settingKey = `timeout_warning_seconds_${role.key}`;
        parsed[role.key] = data[settingKey] ? Math.round(parseInt(data[settingKey]) / 60) : Math.round(DEFAULT_WARNING_SECONDS / 60);
      }
      setThresholds(parsed);
    });
  }, []);

  async function handleSave(roleKey: string) {
    setSaving(prev => ({ ...prev, [roleKey]: true }));
    const seconds = (thresholds[roleKey] ?? Math.round(DEFAULT_WARNING_SECONDS / 60)) * 60;
    await saveSetting(`timeout_warning_seconds_${roleKey}`, String(seconds));
    setSaving(prev => ({ ...prev, [roleKey]: false }));
    setSaved(prev => ({ ...prev, [roleKey]: true }));
    setTimeout(() => setSaved(prev => ({ ...prev, [roleKey]: false })), 3000);
  }

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-semibold">Job Timeout Warnings</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Set a warning threshold per role. When a running job exceeds this time, a non-blocking alert appears on the job card. The job continues running. The hard stop is controlled by <code className="text-xs bg-muted px-1 rounded">max_job_duration_seconds</code>.
        </p>
      </div>
      <div className="flex flex-col gap-3">
        {STOPPABLE_ROLES.map(role => (
          <div key={role.key} className="grid grid-cols-[1fr_auto_auto] items-center gap-4 rounded-md bg-muted/40 px-3 py-2">
            <div>
              <p className="text-sm font-medium">{role.label}</p>
              <p className="text-xs text-muted-foreground">AppSetting: timeout_warning_seconds_{role.key}</p>
            </div>
            <div className="flex items-center gap-2">
              <Input
                type="number"
                min={1}
                value={thresholds[role.key] ?? ""}
                onChange={(e) =>
                  setThresholds(prev => ({ ...prev, [role.key]: e.target.value ? parseInt(e.target.value) : DEFAULT_WARNING_SECONDS / 60 }))
                }
                className="w-24"
              />
              <span className="text-xs text-muted-foreground whitespace-nowrap">min</span>
            </div>
            <Button onClick={() => handleSave(role.key)} disabled={saving[role.key]} size="sm">
              {saving[role.key] ? <Loader2 size={14} className="animate-spin" /> : saved[role.key] ? <CheckCircle2 size={14} /> : "Save"}
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}
