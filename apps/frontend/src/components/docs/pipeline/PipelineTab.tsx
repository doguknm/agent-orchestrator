"use client"

import { useState, useCallback } from "react"
import { ReactFlow, Background, Controls, type NodeTypes } from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import { PIPELINE_VIEWS, type PipelineView } from "../data/pipeline-views"
import { PipelineNode } from "./PipelineNode"
import { StatusLifecycle } from "./StatusLifecycle"

const nodeTypes: NodeTypes = { pipeline: PipelineNode }

const VIEWS: { id: PipelineView; label: string; description: string }[] = [
  {
    id: "manual",
    label: "Manual",
    description: "User selects a model for every agent before submitting. Planner spawns all jobs immediately.",
  },
  {
    id: "auto_route",
    label: "Auto-Route",
    description: "Planner suggests models based on task complexity. Run pauses for user approval before executing.",
  },
  {
    id: "brainstorm",
    label: "Brainstorm",
    description: "Project Manager conducts a multi-turn Q&A with the user to scope the brief before planning.",
  },
]

export function PipelineTab() {
  const [activeView, setActiveView] = useState<PipelineView>("manual")
  const { nodes, edges } = PIPELINE_VIEWS[activeView]

  const activeDesc = VIEWS.find((v) => v.id === activeView)?.description ?? ""

  return (
    <div>
      {/* View toggle */}
      <div className="flex flex-wrap gap-2 mb-4">
        {VIEWS.map((v) => (
          <button
            key={v.id}
            onClick={() => setActiveView(v.id)}
            className={[
              "px-3 py-1.5 rounded-md text-sm font-medium transition-colors border",
              activeView === v.id
                ? "bg-foreground text-background border-foreground"
                : "bg-transparent text-muted-foreground border-border hover:text-foreground hover:border-foreground/40",
            ].join(" ")}
          >
            {v.label}
          </button>
        ))}
      </div>

      <p className="text-sm text-muted-foreground mb-4">{activeDesc}</p>

      {/* Legend */}
      <div className="flex flex-wrap gap-3 mb-4 text-[11px]">
        {(
          [
            { label: "Orchestrator", color: "bg-purple-500" },
            { label: "Developer",    color: "bg-blue-500" },
            { label: "Reviewer",     color: "bg-amber-500" },
            { label: "Support",      color: "bg-emerald-500" },
            { label: "Pause / Wait", color: "border-2 border-dashed border-amber-500/60 bg-amber-500/10" },
            { label: "User action",  color: "bg-muted border border-border" },
          ] as const
        ).map((item) => (
          <span key={item.label} className="flex items-center gap-1.5 text-muted-foreground">
            <span className={`w-3 h-3 rounded-sm ${item.color}`} />
            {item.label}
          </span>
        ))}
      </div>

      {/* React Flow canvas */}
      <div className="h-[520px] rounded-lg border border-border overflow-hidden">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          fitView
          fitViewOptions={{ padding: 0.15 }}
          nodesDraggable={false}
          nodesConnectable={false}
          elementsSelectable={false}
          panOnScroll
          zoomOnScroll
          minZoom={0.3}
          maxZoom={1.5}
          proOptions={{ hideAttribution: true }}
        >
          <Background color="hsl(var(--border))" gap={24} />
          <Controls />
        </ReactFlow>
      </div>

      <StatusLifecycle />
    </div>
  )
}
