const STATUSES = [
  { label: "pending",               color: "bg-slate-500/20 text-slate-400 border-slate-500/30" },
  { label: "running",               color: "bg-yellow-500/20 text-yellow-400 border-yellow-500/30 animate-pulse" },
  { label: "awaiting_approval",     color: "bg-amber-500/20 text-amber-400 border-amber-500/30" },
  { label: "awaiting_human_input",  color: "bg-blue-500/20 text-blue-400 border-blue-500/30" },
  { label: "awaiting_checkpoint",   color: "bg-orange-500/20 text-orange-400 border-orange-500/30" },
  { label: "completed",             color: "bg-green-500/20 text-green-400 border-green-500/30" },
  { label: "failed",                color: "bg-red-500/20 text-red-400 border-red-500/30" },
]

export function StatusLifecycle() {
  return (
    <div className="mt-4 p-4 rounded-lg border border-border bg-muted/30">
      <p className="text-xs font-semibold text-muted-foreground uppercase tracking-widest mb-3">
        Run Status Lifecycle
      </p>
      <div className="flex flex-wrap items-center gap-2">
        {STATUSES.map((s, i) => (
          <div key={s.label} className="flex items-center gap-2">
            <span
              className={`inline-flex items-center px-2 py-0.5 rounded border text-[10px] font-mono font-medium ${s.color}`}
            >
              {s.label}
            </span>
            {i < STATUSES.length - 1 && !(i === 2 || i === 3) && (
              <span className="text-muted-foreground text-xs">→</span>
            )}
            {(i === 2 || i === 3) && (
              <span className="text-muted-foreground text-xs">/</span>
            )}
          </div>
        ))}
      </div>
      <p className="text-[11px] text-muted-foreground mt-2">
        <span className="font-medium text-amber-400">awaiting_approval</span> only in auto-route mode ·{" "}
        <span className="font-medium text-blue-400">awaiting_human_input</span> only in brainstorm mode ·{" "}
        <span className="font-medium text-orange-400">awaiting_checkpoint</span> on reviewer blocker, tester failure, parse error, provider failure, or job timeout
      </p>
    </div>
  )
}
