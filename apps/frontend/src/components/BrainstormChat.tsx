"use client";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { ConversationTurn, HumanInputRequiredPayload } from "@/lib/types";
import { planRun, sendHumanInput } from "@/lib/api";

interface Props {
  runId: string;
  history: ConversationTurn[];
  currentQuestion: HumanInputRequiredPayload | null;
  onUpdate: () => void;
}

export function BrainstormChat({ runId, history, currentQuestion, onUpdate }: Props) {
  const [inputValue, setInputValue] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSend() {
    if (!inputValue.trim()) return;
    setLoading(true);
    try {
      await sendHumanInput(runId, inputValue);
      setInputValue("");
      onUpdate();
    } finally {
      setLoading(false);
    }
  }

  async function handlePlan() {
    setLoading(true);
    try {
      await planRun(runId, inputValue);
      setInputValue("");
      onUpdate();
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col gap-4 rounded-lg border p-4">
      <div className="flex flex-col gap-3 pr-2 max-h-96 overflow-y-auto">
        {history.map((turn, i) => (
          <div
            key={i}
            className={`flex flex-col items-start gap-1 ${
              turn.role === "user" ? "items-end" : ""
            }`}
          >
            <div
              className={`max-w-prose rounded-lg px-3 py-2 text-sm ${
                turn.role === "pm"
                  ? "bg-muted"
                  : "bg-primary text-primary-foreground"
              }`}
            >
              <p>{turn.content}</p>
            </div>
          </div>
        ))}
      </div>

      {currentQuestion && (
        <div className="mt-2">
            <p className="text-sm font-semibold mb-2">Project Manager asks:</p>
            <div className="prose prose-sm p-3 rounded-md border bg-muted/50">
                <p>{currentQuestion.question}</p>
                {currentQuestion.options && currentQuestion.options.length > 0 && (
                    <ul>
                        {currentQuestion.options.map((opt, i) => <li key={i}>{opt}</li>)}
                    </ul>
                )}
            </div>
        </div>
      )}

      <div className="flex flex-col gap-2">
        <Textarea
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          placeholder="Your response..."
          rows={3}
          disabled={loading}
        />
        <div className="flex justify-end gap-2">
          <Button onClick={handleSend} variant="outline" disabled={loading || !inputValue.trim()}>
            Send
          </Button>
          <Button onClick={handlePlan} disabled={loading}>
            Plan
          </Button>
        </div>
      </div>
    </div>
  );
}
