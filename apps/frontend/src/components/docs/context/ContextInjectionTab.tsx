const PLANNER_DAG = `{
  "subtasks": [
    { "index": 0, "role": "solution_designer", "depends_on": [] },
    { "index": 1, "role": "database_architect", "depends_on": [0] },
    { "index": 2, "role": "backend_developer",  "depends_on": [1] }
  ]
}`

const SOLUTION_DESIGNER_OUTPUT = `{
  "type": "architecture_design",
  "components": [
    { "name": "UserService", "technology": "FastAPI" },
    { "name": "AuthService", "technology": "FastAPI" }
  ],
  "api_contracts": [
    { "endpoint": "/users",       "method": "POST" },
    { "endpoint": "/users/{id}",  "method": "GET"  }
  ],
  "data_flows": ["Client → UserService → DB"]
}`

const DB_ARCHITECT_OUTPUT = `{
  "type": "schema_design",
  "tables": [
    {
      "name": "users",
      "columns": ["id", "email", "hashed_password", "created_at"]
    }
  ],
  "indexes": [
    { "table": "users", "column": "email", "unique": true }
  ],
  "migration_steps": ["CREATE TABLE users (...)", "CREATE UNIQUE INDEX ..."]
}`

const BACKEND_RECEIVES = `{
  "job_0": {
    "type": "schema_design",
    "tables": [
      {
        "name": "users",
        "columns": ["id", "email", "hashed_password", "created_at"]
      }
    ],
    "indexes": [
      { "table": "users", "column": "email", "unique": true }
    ],
    "migration_steps": ["CREATE TABLE users (...)", "CREATE UNIQUE INDEX ..."]
  }
}`

const PROMPT_SNIPPET = `## Context from Dependencies

{{dependencies_output}}

## Your Task

Generate the FastAPI route handlers and service layer...`

function CodeBlock({ code }: { code: string }) {
  return (
    <pre className="bg-muted rounded-lg p-4 text-xs font-mono overflow-auto leading-relaxed">
      {code}
    </pre>
  )
}

function Section({
  title,
  children,
}: {
  title: string
  children: React.ReactNode
}) {
  return (
    <section className="flex flex-col gap-3">
      <h3 className="text-sm font-semibold text-foreground">{title}</h3>
      {children}
    </section>
  )
}

export function ContextInjectionTab() {
  return (
    <div className="flex flex-col gap-8 max-w-4xl">
      <Section title="The Template Variable">
        <p className="text-sm text-muted-foreground leading-relaxed">
          Every agent system prompt contains the placeholder{" "}
          <code className="font-mono text-xs bg-muted px-1.5 py-0.5 rounded text-foreground">
            {"{{dependencies_output}}"}
          </code>
          . Before a job runs, the dispatcher resolves this variable by fetching
          the completed output of every upstream job and serializing them as a
          JSON object. The agent sees the full structured output of every job it
          depends on.
        </p>
        <CodeBlock code={PROMPT_SNIPPET} />
      </Section>

      <Section title="Key Mapping">
        <p className="text-sm text-muted-foreground leading-relaxed">
          Dependencies are mapped to zero-indexed keys in the order they appear
          in the job&apos;s{" "}
          <code className="font-mono text-xs bg-muted px-1.5 py-0.5 rounded text-foreground">
            depends_on
          </code>{" "}
          array. An agent with two dependencies receives both under{" "}
          <code className="font-mono text-xs bg-muted px-1.5 py-0.5 rounded text-foreground">
            job_0
          </code>{" "}
          and{" "}
          <code className="font-mono text-xs bg-muted px-1.5 py-0.5 rounded text-foreground">
            job_1
          </code>
          .
        </p>
        <div className="rounded-lg border border-border overflow-hidden">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border bg-muted/50">
                <th className="text-left px-4 py-2 font-semibold text-muted-foreground">Key</th>
                <th className="text-left px-4 py-2 font-semibold text-muted-foreground">Maps to</th>
              </tr>
            </thead>
            <tbody>
              {["job_0", "job_1", "job_2"].map((key, i) => (
                <tr key={key} className="border-b border-border last:border-0">
                  <td className="px-4 py-2 font-mono text-foreground">{key}</td>
                  <td className="px-4 py-2 text-muted-foreground">
                    Output of{" "}
                    <code className="font-mono bg-muted px-1 rounded">
                      depends_on[{i}]
                    </code>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Concrete Example — Backend Developer receives DB Architect output">
        <p className="text-sm text-muted-foreground leading-relaxed">
          The Planner creates this DAG: Solution Designer (index 0) → DB
          Architect (index 1) → Backend Developer (index 2). When Backend
          Developer runs, its{" "}
          <code className="font-mono text-xs bg-muted px-1.5 py-0.5 rounded text-foreground">
            {"{{dependencies_output}}"}
          </code>{" "}
          contains the DB Architect&apos;s{" "}
          <code className="font-mono text-xs bg-muted px-1.5 py-0.5 rounded text-foreground">
            schema_design
          </code>{" "}
          under{" "}
          <code className="font-mono text-xs bg-muted px-1.5 py-0.5 rounded text-foreground">
            job_0
          </code>{" "}
          (DB Architect is its only dependency).
        </p>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="flex flex-col gap-2">
            <p className="text-xs font-semibold text-muted-foreground uppercase tracking-widest">
              Planner DAG
            </p>
            <CodeBlock code={PLANNER_DAG} />
          </div>
          <div className="flex flex-col gap-2">
            <p className="text-xs font-semibold text-muted-foreground uppercase tracking-widest">
              DB Architect output
            </p>
            <CodeBlock code={DB_ARCHITECT_OUTPUT} />
          </div>
          <div className="flex flex-col gap-2">
            <p className="text-xs font-semibold text-muted-foreground uppercase tracking-widest">
              Backend Dev receives
            </p>
            <CodeBlock code={BACKEND_RECEIVES} />
          </div>
        </div>

        <div className="rounded-lg border border-blue-500/30 bg-blue-500/5 px-4 py-3">
          <p className="text-xs text-blue-400 leading-relaxed">
            <span className="font-semibold">Why job_0?</span> The Backend Developer&apos;s{" "}
            <code className="font-mono bg-blue-500/10 px-1 rounded">depends_on</code> array is{" "}
            <code className="font-mono bg-blue-500/10 px-1 rounded">[1]</code> — a single entry pointing to
            the DB Architect (index 1). That one dependency maps to{" "}
            <code className="font-mono bg-blue-500/10 px-1 rounded">job_0</code>. If it also depended on the
            Solution Designer, that would appear as{" "}
            <code className="font-mono bg-blue-500/10 px-1 rounded">job_1</code>.
          </p>
        </div>
      </Section>

      <Section title="Auto Context Summarizer (> 15 KB threshold)">
        <p className="text-sm text-muted-foreground leading-relaxed">
          When the combined dependency payload would exceed{" "}
          <code className="font-mono text-xs bg-muted px-1.5 py-0.5 rounded text-foreground">
            CONTEXT_SUMMARIZER_THRESHOLD_KB
          </code>{" "}
          (default 15 KB), the dispatcher automatically inserts a{" "}
          <code className="font-mono text-xs bg-muted px-1.5 py-0.5 rounded text-foreground">
            context_summarizer
          </code>{" "}
          job before the downstream agent runs. The summarizer compresses
          upstream outputs to under 5 KB without losing schema definitions, API
          contracts, file paths, or security findings. The downstream agent never
          sees the raw payload — it always receives either the compressed summary
          or the original (when under the threshold).
        </p>
        <div className="rounded-lg border border-zinc-500/30 bg-zinc-500/5 px-4 py-3 flex flex-col gap-2">
          <p className="text-xs font-semibold text-zinc-400">How the dispatcher rewires the DAG</p>
          <ol className="flex flex-col gap-1.5 text-xs text-muted-foreground list-decimal list-inside leading-relaxed">
            <li>
              Serialise the raw dependency output and measure its byte size.
            </li>
            <li>
              If size &gt; threshold and the job is not itself a{" "}
              <code className="font-mono bg-muted px-1 rounded">context_summarizer</code>:
              create a new summarizer job with the raw context as its{" "}
              <code className="font-mono bg-muted px-1 rounded">input_context</code>, status{" "}
              <code className="font-mono bg-muted px-1 rounded">ready</code>.
            </li>
            <li>
              Rewire the downstream job&apos;s{" "}
              <code className="font-mono bg-muted px-1 rounded">depends_on</code> to{" "}
              <code className="font-mono bg-muted px-1 rounded">[summarizer_index]</code> and
              set it back to{" "}
              <code className="font-mono bg-muted px-1 rounded">pending</code>.
            </li>
            <li>
              When the summarizer completes, its{" "}
              <code className="font-mono bg-muted px-1 rounded">summary_by_job</code> is
              extracted and injected into the downstream job preserving the original{" "}
              <code className="font-mono bg-muted px-1 rounded">job_N</code> key structure.
            </li>
          </ol>
        </div>
      </Section>
    </div>
  )
}
