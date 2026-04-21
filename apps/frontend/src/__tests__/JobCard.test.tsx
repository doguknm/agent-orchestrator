import { render, screen } from "@testing-library/react";
import { JobCard } from "@/components/JobCard";
import { Job } from "@/lib/types";

const baseJob: Job = {
  id: "job-1", run_id: "run-1", index: 0,
  role: "backend_developer", model: "ollama/codellama:13b",
  description: "Implement auth routes",
  depends_on: [], status: "completed",
  output: null, complexity: 3, estimated_tokens: 4000,
  started_at: null, completed_at: null,
};

it("renders role and model", () => {
  render(<JobCard job={baseJob} tokens="" />);
  expect(screen.getByText("backend_developer")).toBeInTheDocument();
  expect(screen.getByText(/codellama/i)).toBeInTheDocument();
});

it("shows completed badge for completed jobs", () => {
  render(<JobCard job={baseJob} tokens="" />);
  expect(screen.getByText(/completed/i)).toBeInTheDocument();
});

it("renders streaming tokens when running", () => {
  render(<JobCard job={{ ...baseJob, status: "running" }} tokens="async def" />);
  expect(screen.getByText(/async def/)).toBeInTheDocument();
});
