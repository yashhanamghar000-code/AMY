import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../app/App";
import { WORKSPACE_HEADER } from "../services/api/client";

class FakeWebSocket {
  static urls: string[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((m: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  constructor(url: string) {
    FakeWebSocket.urls.push(url);
  }
  close() {}
}

function json(body: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status }));
}

const SESSION = {
  user: { id: "u1", email: "ana@acme.test", full_name: "Ana", has_password: true, created_at: null },
  workspaces: [
    { id: "ws-1", name: "Acme", slug: "acme", plan: "free", plan_status: "active", onboarding_completed: true, role: "owner" },
  ],
};

type Handler = (url: string, init: RequestInit) => Promise<Response> | undefined;

function stubFetch(handler: Handler) {
  const fetchMock = vi.fn((url: string, init: RequestInit = {}) => {
    const handled = handler(url, init);
    if (handled) {
      return handled;
    }
    if (url.endsWith("/auth/me")) {
      return json({ success: true, data: SESSION });
    }
    if (url.endsWith("/auth/config")) {
      return json({ success: true, data: { allow_signup: true, google_enabled: false, mock_mode: true } });
    }
    return json({ detail: "not found" }, 404);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

beforeEach(() => {
  FakeWebSocket.urls = [];
  vi.stubGlobal("WebSocket", FakeWebSocket);
  window.history.replaceState(null, "", "/");
  window.localStorage.clear();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("App", () => {
  it("sends a command for the selected workspace and follows the task", async () => {
    let polls = 0;
    const fetchMock = stubFetch((url) => {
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
      return undefined;
    });

    render(<App />);

    const input = await screen.findByLabelText("Command");
    fireEvent.change(input, { target: { value: "Research AI trends" } });
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Run ↵" }));
    });

    await screen.findByText(/Research Agent activated/);
    await waitFor(() => expect(screen.getAllByText("Task task-1 completed.").length).toBeGreaterThan(0), { timeout: 5000 });

    const commandCall = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/amy/command"));
    expect(commandCall?.[0]).toBe("/api/v1/amy/command");
    expect((commandCall?.[1]?.headers as Record<string, string>)[WORKSPACE_HEADER]).toBe("ws-1");
    expect(FakeWebSocket.urls.at(-1)).toContain("workspace=ws-1");
    expect(screen.getAllByText("Acme").length).toBeGreaterThan(0);
  }, 10000);

  it("redirects to the login page when signed out and signs in", async () => {
    let signedIn = false;
    stubFetch((url) => {
      if (url.endsWith("/auth/me") && !signedIn) {
        return json({ success: false, error: { code: "UNAUTHENTICATED", message: "Sign in" } }, 401);
      }
      if (url.endsWith("/auth/login")) {
        signedIn = true;
        return json({ success: true, data: SESSION });
      }
      return undefined;
    });

    render(<App />);

    fireEvent.change(await screen.findByLabelText("E-mail"), { target: { value: "ana@acme.test" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "secret-123" } });
    expect(window.location.pathname).toBe("/login");
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    });

    expect(await screen.findByLabelText("Command")).toBeTruthy();
    expect(window.location.pathname).toBe("/");
  });

  it("shows onboarding until the company profile is complete", async () => {
    stubFetch((url) => {
      if (url.endsWith("/auth/me")) {
        return json({
          success: true,
          data: { ...SESSION, workspaces: [{ ...SESSION.workspaces[0], onboarding_completed: false }] },
        });
      }
      if (url.endsWith("/workspaces/current/profile")) {
        return json({ success: true, data: { profile: { company_name: "Acme" }, missing: ["industry"] } });
      }
      return undefined;
    });

    render(<App />);

    expect(await screen.findByRole("heading", { name: "Your company" })).toBeTruthy();
    expect((screen.getByLabelText("Company name *") as HTMLInputElement).value).toBe("Acme");
  });

  it("shows a friendly message when the backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    render(<App />);

    expect(await screen.findByText(/Cannot reach the AMY server/)).toBeTruthy();
  });
});
