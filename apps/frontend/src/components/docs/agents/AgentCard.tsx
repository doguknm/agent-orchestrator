import {
  Card,
  CardHeader,
  CardTitle,
  CardAction,
  CardDescription,
  CardContent,
} from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import {
  type AgentDef,
  AGENT_TYPE_COLORS,
  AGENT_TYPE_BORDER,
  AGENT_TYPE_LABEL,
} from "../data/agents"
import { cn } from "@/lib/utils"

function Pill({ label }: { label: string }) {
  return (
    <span className="inline-flex items-center px-1.5 py-0.5 rounded border border-border text-[10px] font-mono text-muted-foreground bg-muted/40">
      {label}
    </span>
  )
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
        {label}
      </span>
      <div className="text-xs text-foreground/80">{value}</div>
    </div>
  )
}

export function AgentCard({ agent }: { agent: AgentDef }) {
  return (
    <Card className={cn("border-l-4", AGENT_TYPE_BORDER[agent.type])}>
      <CardHeader>
        <CardTitle>{agent.label}</CardTitle>
        <CardAction className="flex items-center gap-1.5">
          {agent.addedDate && (
            <Badge className="text-[10px] bg-emerald-500/15 text-emerald-400 border-emerald-500/30" variant="outline">
              {agent.addedDate}
            </Badge>
          )}
          <Badge
            className={cn("text-[10px]", AGENT_TYPE_COLORS[agent.type])}
            variant="outline"
          >
            {AGENT_TYPE_LABEL[agent.type]}
          </Badge>
        </CardAction>
        <CardDescription>{agent.purpose}</CardDescription>
      </CardHeader>

      <CardContent className="flex flex-col gap-3">
        <Row
          label="Default Model"
          value={
            <code className="font-mono text-[11px] bg-muted px-1.5 py-0.5 rounded">
              {agent.defaultModel}
            </code>
          }
        />

        <Row label="Input" value={agent.input} />
        <Row label="Output" value={agent.output} />

        <Row
          label="Depends On"
          value={
            agent.dependsOn.length > 0 ? (
              <div className="flex flex-wrap gap-1 mt-0.5">
                {agent.dependsOn.map((r) => (
                  <Pill key={r} label={r} />
                ))}
              </div>
            ) : (
              <span className="text-muted-foreground">—</span>
            )
          }
        />

        <Row
          label="Used By"
          value={
            agent.dependedOnBy.length > 0 ? (
              <div className="flex flex-wrap gap-1 mt-0.5">
                {agent.dependedOnBy.map((r) => (
                  <Pill key={r} label={r} />
                ))}
              </div>
            ) : (
              <span className="text-muted-foreground">—</span>
            )
          }
        />
      </CardContent>
    </Card>
  )
}
