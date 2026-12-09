import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../app/App";

class FakeWebSocket {
  onopen: (() => void) | null = null;
  onmessage: ((m: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  close() {}
}

function json(body: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status }));
}

beforeEach(() => {
  vi.stubGlobal("WebSocket", FakeWebSocket);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("App command flow", () => {
  it("sends a command and follows the task to completion", async () => {
    let polls = 0;
    const fetchMock = vi.fn((url: string) => {
      if (url.endsWith("/amy/command")) {
        return json({
          success: true,
          data: { task_id: "task-1", intent: "RESEARCH", status: "QUEUED", message: "ok" },
        });
      }
      if (url.endsWith("/tasks/task-1")) {
        polls += 1;
        return json({
          success: true,
          data: { id: "task-1", command: "x", task_type: "RESEARCH", status: polls > 1 ? "COMPLETED" : "RUNNING" },
        });
      }
      return json({ detail: "not found" }, 404);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    fireEvent.change(screen.getByLabelText("Command"), { target: { value: "Research AI trends" } });
    await act(async () => {
      fireEvent.click(screen.getByText("SEND ↗"));
    });

    await screen.findByText(/Research Agent activated/);
    await waitFor(() => expect(screen.getAllByText("Task task-1 completed.").length).toBeGreaterThan(0), { timeout: 5000 });

    const commandCall = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/amy/command"));
    expect(commandCall?.[0]).toBe("/api/v1/amy/command");
  }, 10000);

  it("shows a friendly message when the backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    render(<App />);

    await act(async () => {
      fireEvent.click(screen.getByText("Research trends"));
    });

    expect(await screen.findByText(/couldn't reach the AMY backend/)).toBeTruthy();
  });
});
