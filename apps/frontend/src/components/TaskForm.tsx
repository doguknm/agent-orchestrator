"use client";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { createRun } from "@/lib/api";
import { CreateRunRequest } from "@/lib/types";

const PM_MODELS = ["claude-haiku-4-5", "claude-sonnet-4-6", "ollama/llama3.1:8b"];

interface Props {
  onRunCreated: (runId: string) => void;
}

export function TaskForm({ onRunCreated }: Props) {
  const [taskDescription, setTaskDescription] = useState("");
  const [pmModel, setPmModel] = useState("claude-haiku-4-5");
  const [brainstorm, setBrainstorm] = useState(false);
  const [routingMode, setRoutingMode] = useState<"manual" | "auto_route">("manual");
  const [loading, setLoading] = useState(false);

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

      {/* PM section — always visible */}
      <div className="flex flex-col gap-4 rounded-lg border p-4">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Project Manager
        </h3>
        <div className="flex flex-col gap-2">
          <Label htmlFor="pm-model">Project Manager Model</Label>
          <Select value={pmModel} onValueChange={setPmModel}>
            <SelectTrigger id="pm-model">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {PM_MODELS.map((m) => (
                <SelectItem key={m} value={m}>
                  {m}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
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
      <div className="flex gap-2">
        <Button
          type="button"
          variant={routingMode === "manual" ? "default" : "outline"}
          onClick={() => setRoutingMode("manual")}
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

      <Button type="submit" disabled={loading}>
        {loading ? "Starting…" : "Start Task"}
      </Button>
    </form>
  );
}
