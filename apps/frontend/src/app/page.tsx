"use client";
import { useRouter } from "next/navigation";
import { TaskForm } from "@/components/TaskForm";

export default function HomePage() {
  const router = useRouter();
  return (
    <main className="min-h-screen bg-background py-12">
      <h1 className="text-2xl font-bold text-center mb-8">Multi-Agent Orchestrator</h1>
      <TaskForm onRunCreated={(id) => router.push(`/runs/${id}`)} />
    </main>
  );
}
