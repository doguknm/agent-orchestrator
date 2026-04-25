import { AGENT_DEFS } from "../data/agents"
import { AgentCard } from "./AgentCard"

export function AgentReferenceTab() {
  return (
    <div>
      <p className="text-sm text-muted-foreground mb-6">
        Each agent is an LLM call with a specialized system prompt. They run in parallel where their
        dependencies allow, and pass structured JSON outputs downstream.
      </p>
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {AGENT_DEFS.map((agent) => (
          <AgentCard key={agent.role} agent={agent} />
        ))}
      </div>
    </div>
  )
}
