"use client"

import { useState } from "react"
import { PipelineTab } from "./pipeline/PipelineTab"
import { AgentReferenceTab } from "./agents/AgentReferenceTab"
import { ContextInjectionTab } from "./context/ContextInjectionTab"
import { ChangelogTab } from "./changelog/ChangelogTab"

type Tab = "pipeline" | "agents" | "context" | "changelog"

const TABS: { id: Tab; label: string; description: string }[] = [
  {
    id: "pipeline",
    label: "Pipeline Overview",
    description: "End-to-end flow from task submission to completion",
  },
  {
    id: "agents",
    label: "Agent Reference",
    description: "All 15 agents — roles, models, inputs, and outputs",
  },
  {
    id: "context",
    label: "Context Injection",
    description: "How agent outputs become inputs to downstream agents",
  },
  {
    id: "changelog",
    label: "Changelog",
    description: "Agent system updates by date",
  },
]

export function DocsPage() {
  const [activeTab, setActiveTab] = useState<Tab>("pipeline")

  return (
    <div className="max-w-6xl mx-auto px-6">
      <div className="mb-8">
        <h1 className="text-2xl font-semibold text-foreground">Documentation</h1>
        <p className="text-sm text-muted-foreground mt-1">
          How myProjectTeam orchestrates multi-agent software development
        </p>
      </div>

      {/* Tab bar */}
      <div className="flex border-b border-border mb-8 gap-1">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={[
              "px-4 py-2.5 text-sm font-medium transition-colors border-b-2 -mb-px",
              activeTab === tab.id
                ? "border-foreground text-foreground"
                : "border-transparent text-muted-foreground hover:text-foreground hover:border-border",
            ].join(" ")}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab description */}
      <p className="text-xs text-muted-foreground uppercase tracking-widest font-semibold mb-6">
        {TABS.find((t) => t.id === activeTab)?.description}
      </p>

      {/* Tab panels */}
      {activeTab === "pipeline"   && <PipelineTab />}
      {activeTab === "agents"     && <AgentReferenceTab />}
      {activeTab === "context"    && <ContextInjectionTab />}
      {activeTab === "changelog"  && <ChangelogTab />}
    </div>
  )
}
