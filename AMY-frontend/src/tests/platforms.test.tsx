import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { OtherNetworks } from "../features/posts/OtherNetworks";
import { adaptedPosterUrl } from "../services/api/platforms";
import type { Post } from "../types/content";

const DATA = {
  post_id: "p1",
  has_poster: true,
  note: "AMY prepares these versions only; copy them into each network yourself.",
  versions: [
    { platform: "instagram", label: "Instagram", text: "IG text", parts: ["IG text"], length: 7, limit: 2200, ratio: "4:5", notes: ["Instagram needs a picture."] },
    { platform: "x", label: "X", text: "a 1/2\n\n---\n\nb 2/2", parts: ["a 1/2", "b 2/2"], length: 5, limit: 280, ratio: "16:9", notes: ["thread of 2"] },
    { platform: "facebook", label: "Facebook", text: "FB", parts: ["FB"], length: 2, limit: 63206, ratio: "1:1", notes: [] },
  ],
};

afterEach(() => vi.unstubAllGlobals());

describe("other networks", () => {
  it("shows each network's version, copies it and links the resized poster", async () => {
    const fetchMock = vi.fn(async (_url: string) => new Response(JSON.stringify({ success: true, data: DATA }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    const writeText = vi.fn(async () => undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });

    const { container } = render(<OtherNetworks post={{ id: "p1", hook: "h", body: "b", cta: "c" } as Post} />);
    const details = container.querySelector("details") as HTMLDetailsElement;
    details.open = true;
    fireEvent(details, new Event("toggle"));

    expect(await screen.findByText("IG text")).toBeTruthy();
    expect(String(fetchMock.mock.calls[0][0])).toContain("/content/p1/adaptations");
    expect(screen.getByText("Download poster (4:5)").getAttribute("href")).toContain("/content/p1/adaptations/instagram/poster");

    fireEvent.click(screen.getByRole("tab", { name: "X" }));
    expect(screen.getByText("thread of 2")).toBeTruthy();
    fireEvent.click(screen.getByText("Copy 2"));
    expect(writeText).toHaveBeenCalledWith("b 2/2");
    expect(await screen.findByText("Copied ✓")).toBeTruthy();
  });

  it("builds a download URL for the chosen network", () => {
    expect(adaptedPosterUrl("a b", "facebook")).toMatch(/\/content\/a%20b\/adaptations\/facebook\/poster/);
  });
});
