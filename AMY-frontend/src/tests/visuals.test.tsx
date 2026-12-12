import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ChartEditor, MAX_CHART_ROWS, TemplateGallery } from "../features/create/PosterStudio";
import { setApiWorkspace } from "../services/api/client";
import {
  composePoster,
  editPosterPicture,
  getResearchFigures,
  templatePreviewUrl,
  uploadPhoto,
} from "../services/api/creative";
import type { ChartItem, PosterTemplate } from "../types/creative";

afterEach(() => {
  vi.unstubAllGlobals();
  setApiWorkspace(null);
});

function stubFetch(data: unknown = {}) {
  const fetchMock = vi.fn(
    async (_url: string, _init: { body?: unknown; method?: string }) =>
      new Response(JSON.stringify({ success: true, data }), { status: 200 })
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const STAT: PosterTemplate = {
  id: "stat",
  label: "Key number",
  description: "One number",
  layout: "stat",
  style: "minimal",
  background: "brand",
  badge: "",
  fields: { headline: "The number" },
};

describe("visual tools API", () => {
  it("composes instant posters and edits pictures", async () => {
    const fetchMock = stubFetch({ id: "a2", task_id: "t1" });
    await composePoster("p1", { background: "brand", template: "chart", chart: [{ label: "A", value: 3 }] });
    await editPosterPicture("a 1", "evening scene", 0.5);
    expect(fetchMock.mock.calls[0][0]).toContain("/creative/posters");
    expect(JSON.parse(String(fetchMock.mock.calls[0][1].body))).toEqual({
      post_id: "p1",
      background: "brand",
      template: "chart",
      chart: [{ label: "A", value: 3 }],
    });
    expect(fetchMock.mock.calls[1][0]).toContain("/creative/posters/a%201/edit");
    expect(JSON.parse(String(fetchMock.mock.calls[1][1].body))).toEqual({ instruction: "evening scene", strength: 0.5 });
  });

  it("uploads photos as multipart and asks for figures by post", async () => {
    const fetchMock = stubFetch({ id: "ph1", figures: [], note: "" });
    await uploadPhoto(new File(["x"], "a.jpg", { type: "image/jpeg" }), "p1");
    await getResearchFigures("p1");
    expect(fetchMock.mock.calls[0][0]).toContain("/creative/photos?post_id=p1");
    expect(fetchMock.mock.calls[0][1].body).toBeInstanceOf(FormData);
    expect(fetchMock.mock.calls[1][0]).toContain("/creative/figures?post_id=p1");
  });

  it("builds template preview URLs with the workspace", () => {
    setApiWorkspace("w1");
    expect(templatePreviewUrl("stat")).toMatch(/\/creative\/templates\/stat\/preview\?workspace=w1$/);
  });
});

describe("poster studio", () => {
  it("lets you pick a template or the free layout", () => {
    const onChange = vi.fn();
    render(<TemplateGallery templates={[STAT]} value="" onChange={onChange} />);
    fireEvent.click(screen.getByRole("radio", { name: /Key number/ }));
    expect(onChange).toHaveBeenCalledWith(STAT);
    fireEvent.click(screen.getByRole("radio", { name: /Free layout/ }));
    expect(onChange).toHaveBeenLastCalledWith(null);
  });

  it("adds research figures to the chart, up to the limit", async () => {
    stubFetch({
      research_topic: "x",
      note: "Only numbers that appear word for word in the sources are listed.",
      figures: [
        { value: "62%", number: 62, unit: "%", sentence: "62% of teams…", url: "https://a.test/x", domain: "a.test", title: "A" },
      ],
    });
    let rows: ChartItem[] = [];
    const { rerender } = render(
      <ChartEditor rows={rows} unit="%" postId="p1" onRows={(r) => (rows = r)} onUnit={() => undefined} />
    );
    fireEvent.click(screen.getByRole("button", { name: "Find numbers in research" }));
    fireEvent.click(await screen.findByRole("button", { name: "Add to chart" }));
    expect(rows).toEqual([{ label: "a.test", value: 62 }]);

    const full = Array.from({ length: MAX_CHART_ROWS }, (_, i) => ({ label: `B${i}`, value: i }));
    rerender(<ChartEditor rows={full} unit="%" postId="p1" onRows={() => undefined} onUnit={() => undefined} />);
    expect((screen.getByRole("button", { name: "Add bar" }) as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByRole("button", { name: "Add to chart" }) as HTMLButtonElement).disabled).toBe(true);
  });
});
