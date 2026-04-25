"use client"

import { Handle, Position } from "@xyflow/react"
import { cn } from "@/lib/utils"
import { AGENT_TYPE_BORDER } from "../data/agents"
import type { PipelineNodeData } from "../data/pipeline-views"

const NODE_STYLE: Record<string, string> = {
  normal:     "bg-card border border-border border-l-4",
  pause:      "bg-amber-500/10 border border-dashed border-amber-500/60",
  user:       "bg-muted border border-border",
  completion: "bg-green-500/10 border border-green-500/50",
}

export function PipelineNode({ data }: { data: PipelineNodeData }) {
  const style = data.nodeStyle ?? "normal"

  const borderAccent =
    style === "normal" && data.agentType
      ? AGENT_TYPE_BORDER[data.agentType]
      : ""

  return (
    <div
      className={cn(
        "rounded-lg px-3 py-2 min-w-[148px] text-center select-none",
        NODE_STYLE[style],
        borderAccent
      )}
    >
      <Handle
        type="target"
        position={Position.Top}
        style={{ visibility: "hidden" }}
      />
      <p className="text-xs font-semibold text-foreground leading-tight">
        {data.label}
      </p>
      {data.sublabel && (
        <p className="text-[10px] text-muted-foreground mt-0.5 font-mono">
          {data.sublabel}
        </p>
      )}
      <Handle
        type="source"
        position={Position.Bottom}
        style={{ visibility: "hidden" }}
      />
    </div>
  )
}
