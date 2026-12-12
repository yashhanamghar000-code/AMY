import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { WeekdayPicker } from "../features/calendar/PlanningPanels";
import { PostResults } from "../features/posts/PostResults";
import { sendCommand } from "../services/api/amy";
import {
  createRecurring,
  getBestTimes,
  listNotifications,
  markNotificationRead,
  recordMetrics,
  startAutopilot,
  updateRecurring,
} from "../services/api/planning";
import { commandCenterReducer, createInitialState } from "../store/commandCenterStore";
import type { Post } from "../types/content";

afterEach(() => {
  vi.unstubAllGlobals();
});

function stubFetch(data: unknown = {}) {
  const fetchMock = vi.fn(
    async (_url: string, _init: { body?: string; method?: string }) =>
      new Response(JSON.stringify({ success: true, data }), { status: 200 })
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const body = (mock: ReturnType<typeof stubFetch>, call: number) => JSON.parse(mock.mock.calls[call][1].body ?? "");

describe("planning API", () => {
  it("starts the autopilot and sends commands with the time zone", async () => {
    const fetchMock = stubFetch({ task_id: "t1", posts: 8 });
    await startAutopilot({ weeks: 4, weekdays: [1, 3], time: "09:00", timezone: "Europe/Berlin", with_posters: true, background: "brand" });
    expect(fetchMock.mock.calls[0][0]).toContain("/calendar/autopilot");
    expect(body(fetchMock, 0)).toMatchObject({ weeks: 4, weekdays: [1, 3], timezone: "Europe/Berlin" });
    await sendCommand("plan 4 weeks of posts");
    expect(body(fetchMock, 1).message).toBe("plan 4 weeks of posts");
    expect(typeof body(fetchMock, 1).timezone).toBe("string");
  });

  it("calls the recurring, metrics, best-time and notification endpoints", async () => {
    const fetchMock = stubFetch({ items: [], unread: 0 });
    await createRecurring({ action: "command", command: "research AI", frequency: "weekly", weekday: 0, time: "08:00", timezone: "UTC" });
    await updateRecurring("r 1", { status: "PAUSED" });
    await recordMetrics("p1", { reactions: 3, comments: 1, reposts: 0 });
    await getBestTimes("America/New_York");
    await listNotifications();
    await markNotificationRead("n1");
    const urls = fetchMock.mock.calls.map((c) => c[0]);
    expect(urls[1]).toContain("/recurring/r%201");
    expect(fetchMock.mock.calls[1][1].method).toBe("PATCH");
    expect(urls[2]).toContain("/content/p1/metrics");
    expect(urls[3]).toContain("/calendar/best-times?timezone=America%2FNew_York");
    expect(urls[5]).toContain("/notifications/n1/read");
  });
});

describe("content plan in the chat", () => {
  it("does not add a chat line per post and explains the approval step at the end", () => {
    let state = commandCenterReducer(createInitialState(), {
      type: "command/accepted", taskId: "p1", agent: null, agentName: "AMY", intent: "CONTENT_PLAN",
    });
    expect(state.messages.at(-1)?.text).toContain("content plan");
    const count = state.messages.length;
    state = commandCenterReducer(state, { type: "task/step", taskId: "p1", agent: "creative" });
    state = commandCenterReducer(state, { type: "task/step", taskId: "p1", agent: "content" });
    expect(state.messages.length).toBe(count);
    expect(state.activeAgent).toBe("content");
    state = commandCenterReducer(state, { type: "task/finished", taskId: "p1", status: "COMPLETED" });
    expect(state.messages.at(-1)?.text).toContain("wait for approval");
    expect(state.messages.at(-1)?.text).toContain("nothing is published");
  });
});

describe("planning components", () => {
  it("limits how many weekdays can be picked", () => {
    const onChange = vi.fn();
    render(<WeekdayPicker value={[0, 1]} onChange={onChange} max={2} />);
    fireEvent.click(screen.getByLabelText("Wed"));
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.click(screen.getByLabelText("Mon"));
    expect(onChange).toHaveBeenCalledWith([1]);
  });

  it("saves results of a published post", async () => {
    const fetchMock = stubFetch({});
    const onSaved = vi.fn();
    const post = { id: "p9", status: "PUBLISHED", title: "x", hook: "", body: "", cta: "", hashtags: [], created_at: 1 } as Post;
    render(<PostResults post={post} onSaved={onSaved} />);
    fireEvent.change(screen.getByLabelText("Reactions"), { target: { value: "12" } });
    fireEvent.change(screen.getByLabelText("Comments"), { target: { value: "3" } });
    fireEvent.click(screen.getByRole("button", { name: "Save results" }));
    await screen.findByText("Results saved.");
    expect(body(fetchMock, 0)).toEqual({ reactions: 12, comments: 3, reposts: 0 });
    expect(onSaved).toHaveBeenCalled();
  });
});
