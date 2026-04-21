import { RunView } from "@/components/RunView";

export default async function RunPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <main className="min-h-screen bg-background py-12">
      <h1 className="text-xl font-bold text-center mb-6">Run {id}</h1>
      <RunView runId={id} />
    </main>
  );
}
