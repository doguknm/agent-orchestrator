import { render, act } from "@testing-library/react";
import { SSEStream } from "@/components/SSEStream";
import { vi } from "vitest";

class MockEventSource {
  listeners: Record<string, ((e: MessageEvent) => void)[]> = {};
  constructor(public url: string) {}
  addEventListener(type: string, fn: (e: MessageEvent) => void) {
    (this.listeners[type] ??= []).push(fn);
  }
  close() {}
}

let mockES: MockEventSource;
vi.stubGlobal("EventSource", class {
  constructor(url: string) { mockES = new MockEventSource(url); return mockES; }
  addEventListener(...args: Parameters<MockEventSource["addEventListener"]>) {
    mockES.addEventListener(...args);
  }
  close() {}
});

it("calls onEvent when SSE message arrives", async () => {
  const onEvent = vi.fn();
  render(<SSEStream runId="run-1" onEvent={onEvent} />);

  act(() => {
    mockES.listeners["job_started"]?.[0]?.(
      { data: JSON.stringify({ job_id: "j1" }) } as MessageEvent
    );
  });

  expect(onEvent).toHaveBeenCalledWith("job_started", { job_id: "j1" });
});
