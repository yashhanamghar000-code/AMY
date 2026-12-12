import { afterEach, describe, expect, it, vi } from "vitest";

import { splitSamples } from "../features/settings/VoiceLearning";
import { setApiWorkspace } from "../services/api/client";
import { generatePost, getVariations, repurposeArticle, scoreHashtags } from "../services/api/content";
import { assetUrl } from "../services/api/creative";

afterEach(() => {
  vi.unstubAllGlobals();
  setApiWorkspace(null);
});

function stubFetch(data: unknown = {}) {
  const fetchMock = vi.fn(
    async (_url: string, _init: { body?: string }) => new Response(JSON.stringify({ success: true, data }), { status: 200 })
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("writing tools API", () => {
  it("sends the tone only when chosen", async () => {
    const fetchMock = stubFetch({ task_id: "t" });
    await generatePost("AI in retail");
    await generatePost("AI in retail", "bold");
    expect(JSON.parse(fetchMock.mock.calls[0][1].body ?? "")).toEqual({ topic: "AI in retail" });
    expect(JSON.parse(fetchMock.mock.calls[1][1].body ?? "")).toEqual({ topic: "AI in retail", tone: "bold" });
  });

  it("posts to the per-post tool endpoints", async () => {
    const fetchMock = stubFetch([]);
    await getVariations("p 1", "friendly");
    await scoreHashtags("p1", ["#Retail"]);
    expect(fetchMock.mock.calls[0][0]).toContain("/content/p%201/variations");
    expect(JSON.parse(fetchMock.mock.calls[1][1].body ?? "")).toEqual({ tags: ["#Retail"] });
  });

  it("repurposes from a URL or text", async () => {
    const fetchMock = stubFetch([]);
    await repurposeArticle({ url: "https://example.com/a", count: 2 });
    expect(fetchMock.mock.calls[0][0]).toContain("/content/repurpose");
    expect(JSON.parse(fetchMock.mock.calls[0][1].body ?? "")).toEqual({ url: "https://example.com/a", count: 2 });
  });

  it("builds carousel PDF and page URLs", () => {
    setApiWorkspace("w1");
    expect(assetUrl("a1", "pdf", true)).toContain("format=pdf");
    expect(assetUrl("a1", undefined, false, 3)).toMatch(/workspace=w1.*page=3/);
  });
});

describe("voice samples", () => {
  it("splits pasted posts on --- lines", () => {
    const text = "First post\nwith two lines\n---\nSecond post\n\n ---- \nThird";
    expect(splitSamples(text)).toEqual(["First post\nwith two lines", "Second post", "Third"]);
    expect(splitSamples("  ")).toEqual([]);
  });
});
