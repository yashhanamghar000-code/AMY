import { act, fireEvent, render, renderHook, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const runCommand = vi.fn(async () => undefined);
const live = { state: { postSignal: null as null | { at: number; ok: boolean } } };

vi.mock("../contexts/AuthContext", () => ({ useAuth: () => ({ can: () => true }) }));
vi.mock("../contexts/CommandCenterContext", () => ({ useCommandCenter: () => ({ runCommand }) }));
vi.mock("../features/playground/AgentLiveContext", () => ({ useAgentLive: () => live }));

import { RouterProvider } from "../app/router";
import { Celebration } from "../components/common/Celebration";
import { StandupCard } from "../features/playground/components/StandupCard";
import { createTeam, WORKER_BY_ID, workerActivity } from "../features/playground/team";
import { useVoiceInput } from "../hooks/useVoiceInput";

const STANDUP = {
  date: "2026-06-10",
  timezone: "UTC",
  summary: "Since yesterday: 2 post drafts finished. Waiting: 1 post to review.",
  done: { tasks: 2, by_type: {}, published: 0, failed: 0 },
  waiting: { review: 1, approved: 0, drafts: 0, review_titles: ["A"] },
  today: [],
  suggestions: [
    { id: "review", text: "Review 1 post", command: null, link: "/posts?status=REVIEW" },
    { id: "trends", text: "Run the trend radar", command: "Run the trend radar", link: null },
  ],
};

function stubFetch(byPath: Record<string, unknown>) {
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    const key = Object.keys(byPath).find((k) => url.includes(k));
    return new Response(JSON.stringify({ success: true, data: key ? byPath[key] : {} }), { status: 200 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

beforeEach(() => localStorage.clear());
afterEach(() => {
  vi.unstubAllGlobals();
  runCommand.mockClear();
});

describe("speech bubbles", () => {
  it("say what the agent reports, never invented text", () => {
    const w = { ...createTeam().content, mode: "working" as const, message: "Writing hooks", progress: 40 };
    expect(workerActivity(WORKER_BY_ID.content, w)).toBe("Writing hooks · 40%");
    expect(workerActivity(WORKER_BY_ID.content, createTeam().content)).toBe("Waiting for work");
  });
});

describe("daily standup", () => {
  it("opens once a day and runs suggested tasks", async () => {
    const fetchMock = stubFetch({ "/standup": STANDUP });
    const { unmount } = render(<RouterProvider><StandupCard /></RouterProvider>);
    expect(await screen.findByText(STANDUP.summary)).toBeTruthy();
    expect(String(fetchMock.mock.calls[0][0])).toContain("/standup?timezone=");
    fireEvent.click(screen.getByText("▸ Run the trend radar"));
    expect(runCommand).toHaveBeenCalledWith("Run the trend radar");
    expect(screen.getByText("▸ Review 1 post").closest("a")?.getAttribute("href")).toBe("/posts?status=REVIEW");
    unmount();

    render(<RouterProvider><StandupCard /></RouterProvider>); // same day: starts folded
    await screen.findByLabelText("Toggle standup");
    expect(screen.queryByText(STANDUP.summary)).toBeNull();
  });
});

describe("confetti", () => {
  it("bursts only on a new successful publish", () => {
    const { rerender } = render(<Celebration />);
    expect(screen.queryByText(/Published on LinkedIn/)).toBeNull();
    live.state = { postSignal: { at: 1, ok: false } };
    rerender(<Celebration />);
    expect(screen.queryByText(/Published on LinkedIn/)).toBeNull();
    live.state = { postSignal: { at: 2, ok: true } };
    rerender(<Celebration />);
    expect(screen.getByText(/Published on LinkedIn/)).toBeTruthy();
    live.state = { postSignal: null };
  });
});

describe("voice input", () => {
  const handlers = () => ({
    onStart: vi.fn(),
    onEnd: vi.fn(),
    onError: vi.fn(),
    onUnsupported: vi.fn(),
    onResult: vi.fn(),
  });

  it("falls back to the browser when the server has no speech model", async () => {
    stubFetch({ "/voice/status": { enabled: true, method: "browser", max_seconds: 30 } });
    const h = handlers();
    const { result } = renderHook(() => useVoiceInput(h));
    await act(() => result.current());
    expect(h.onUnsupported).toHaveBeenCalled(); // jsdom has no SpeechRecognition
  });

  it("records and uploads to the server's local model", async () => {
    const fetchMock = stubFetch({
      "/voice/status": { enabled: true, method: "server", max_seconds: 30 },
      "/voice/transcribe": { text: "research retail trends" },
    });
    const track = { stop: vi.fn() };
    vi.stubGlobal("navigator", { mediaDevices: { getUserMedia: vi.fn(async () => ({ getTracks: () => [track] })) } });
    class FakeRecorder {
      state = "inactive";
      mimeType = "audio/webm";
      ondataavailable: ((e: { data: Blob }) => void) | null = null;
      onstop: (() => void) | null = null;
      start() {
        this.state = "recording";
      }
      stop() {
        this.state = "inactive";
        this.ondataavailable?.({ data: new Blob(["abc"], { type: "audio/webm" }) });
        this.onstop?.();
      }
    }
    vi.stubGlobal("MediaRecorder", FakeRecorder);
    const h = handlers();
    const { result } = renderHook(() => useVoiceInput(h));
    await act(() => result.current()); // start
    expect(h.onStart).toHaveBeenCalled();
    await act(() => result.current()); // stop → upload
    await waitFor(() => expect(h.onResult).toHaveBeenCalledWith("research retail trends"));
    expect(track.stop).toHaveBeenCalled();
    const upload = fetchMock.mock.calls.find((c) => String(c[0]).includes("/voice/transcribe"));
    expect(upload?.[1]?.body).toBeInstanceOf(FormData);
  });
});
