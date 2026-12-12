import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { QualityBadge, SourceList } from "../features/research/ResearchPage";
import {
  addWatch,
  checkWatches,
  generatePostFromResearch,
  listResearch,
  runTrendRadar,
  updateResearch,
} from "../services/api/research";
import { commandCenterReducer, createInitialState } from "../store/commandCenterStore";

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

describe("research API", () => {
  it("filters the library and reuses research for a post", async () => {
    const fetchMock = stubFetch([]);
    await listResearch();
    await listResearch({ q: " retail AI ", saved: true });
    await updateResearch("r 1", { saved: true });
    await generatePostFromResearch("r1");
    const calls = fetchMock.mock.calls;
    expect(calls[0][0]).toMatch(/\/research$/);
    expect(calls[1][0]).toContain("/research?q=retail+AI&saved=true");
    expect(calls[2][0]).toContain("/research/r%201");
    expect(calls[2][1].method).toBe("PATCH");
    expect(calls[3][0]).toContain("/content/generate");
    expect(JSON.parse(calls[3][1].body ?? "")).toEqual({ research_id: "r1" });
  });

  it("starts the trend radar and the competitor watch", async () => {
    const fetchMock = stubFetch({ task_id: "t1" });
    await runTrendRadar();
    await addWatch({ name: "Rival", url: "rival.test/blog" });
    await checkWatches();
    const urls = fetchMock.mock.calls.map((c) => c[0]);
    expect(urls[0]).toContain("/research/trends");
    expect(urls[1]).toContain("/competitors/watch");
    expect(urls[2]).toContain("/competitors/watch/check");
    expect(fetchMock.mock.calls.every((c) => c[1].method === "POST")).toBe(true);
  });
});

describe("source quality", () => {
  it("shows the label, score and reasons", () => {
    render(
      <SourceList
        showReasons
        sources={[
          {
            title: "Report",
            url: "https://stats.example.gov/r",
            domain: "stats.example.gov",
            published_at: "2026-05-01T00:00:00Z",
            quality: { score: 90, label: "high", reasons: ["Published in the last 3 months", "Official / academic domain"] },
          },
          { title: "Old", url: "https://b.test", domain: "b.test" },
        ]}
      />
    );
    expect(screen.getByText("high 90")).toBeTruthy();
    expect(screen.getByText(/Official \/ academic domain/, { selector: ".quality-reasons" })).toBeTruthy();
    expect(screen.getByText(/2026-05-01/)).toBeTruthy();
  });

  it("renders nothing without a score", () => {
    const { container } = render(<QualityBadge quality={null} />);
    expect(container.textContent).toBe("");
  });
});

describe("intelligence tasks in the chat", () => {
  it("points to the Research page when the trend radar finishes", () => {
    let state = commandCenterReducer(createInitialState(), {
      type: "command/accepted", taskId: "t1", agent: "research", agentName: "Research", intent: "TREND_SCAN",
    });
    state = commandCenterReducer(state, { type: "task/finished", taskId: "t1", status: "COMPLETED" });
    expect(state.messages.at(-1)?.text).toContain("Research page");
  });
});
