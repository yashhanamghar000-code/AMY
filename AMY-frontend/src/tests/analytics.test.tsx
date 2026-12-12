import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { WeeklyChart } from "../features/analytics/AnalyticsPage";
import { createExperiment, getAnalyticsOverview, listExperiments } from "../services/api/analytics";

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

describe("analytics API", () => {
  it("sends the time zone and creates poster tests", async () => {
    const fetchMock = stubFetch([]);
    await getAnalyticsOverview("Europe/Berlin");
    await listExperiments();
    await createExperiment({ post_a: "p1" });
    const calls = fetchMock.mock.calls;
    expect(calls[0][0]).toContain("/analytics/overview?timezone=Europe%2FBerlin");
    expect(calls[1][0]).toContain("/analytics/experiments");
    expect(calls[2][1].method).toBe("POST");
    expect(JSON.parse(calls[2][1].body ?? "")).toEqual({ post_a: "p1" });
  });
});

describe("weekly chart", () => {
  it("scales bars to the best week and labels each bar", () => {
    const { container } = render(
      <WeeklyChart
        weeks={[
          { week_start: "2026-05-04", published: 1, measured: 1, engagement: 10 },
          { week_start: "2026-05-11", published: 2, measured: 1, engagement: 40 },
          { week_start: "2026-05-18", published: 0, measured: 0, engagement: 0 },
        ]}
      />
    );
    const bars = container.querySelectorAll<HTMLElement>(".week-bar");
    expect(bars[0].style.height).toBe("25%");
    expect(bars[1].style.height).toBe("100%");
    expect(bars[2].style.height).toBe("0%");
    expect(screen.getByLabelText(/Week of 2026-05-11: 40 engagements from 1 measured of 2 published/)).toBeTruthy();
  });
});
