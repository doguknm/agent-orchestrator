import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { TaskForm } from "@/components/TaskForm";
import { vi } from "vitest";

vi.mock("@/lib/api", () => ({
  createRun: vi.fn().mockResolvedValue({ id: "run-abc", status: "pending" }),
}));

describe("TaskForm", () => {
  it("renders task description textarea", () => {
    render(<TaskForm onRunCreated={vi.fn()} />);
    expect(screen.getByPlaceholderText(/describe your task/i)).toBeInTheDocument();
  });

  it("shows PM model selector always", () => {
    render(<TaskForm onRunCreated={vi.fn()} />);
    expect(screen.getByLabelText(/project manager model/i)).toBeInTheDocument();
  });

  it("shows brainstorm toggle", () => {
    render(<TaskForm onRunCreated={vi.fn()} />);
    const matches = screen.getAllByLabelText(/brainstorm/i);
    expect(matches.length).toBeGreaterThan(0);
  });

  it("calls onRunCreated after submit", async () => {
    const onRunCreated = vi.fn();
    render(<TaskForm onRunCreated={onRunCreated} />);
    await userEvent.type(
      screen.getByPlaceholderText(/describe your task/i),
      "Build auth system"
    );
    fireEvent.click(screen.getByRole("button", { name: /start/i }));
    await waitFor(() => expect(onRunCreated).toHaveBeenCalledWith("run-abc"));
  });
});
