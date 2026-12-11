import { afterEach, describe, expect, it, vi } from "vitest";

import { resolveRoute } from "../app/routes";
import { roleCan } from "../contexts/AuthContext";
import { applyEvent, overallPercent, startProgress } from "../features/create/campaignProgress";
import { readCampaignResult } from "../features/create/campaignResult";
import { normalizeColors } from "../features/settings/BrandAssets";
import { apiRequest, setApiWorkspace } from "../services/api/client";
import { assetUrl } from "../services/api/creative";

afterEach(() => {
  vi.unstubAllGlobals();
  setApiWorkspace(null);
});

describe("campaign progress", () => {
  it("follows real events of its own task only", () => {
    let p = startProgress("t1");
    p = applyEvent(p, { type: "agent.started", task_id: "t1", agent: "research" });
    p = applyEvent(p, { type: "agent.progress", task_id: "other", agent: "content", message: "x", progress: 50 });
    expect(p.steps.map((s) => s.state)).toEqual(["running", "waiting", "waiting"]);

    p = applyEvent(p, { type: "agent.completed", task_id: "t1", agent: "research" });
    p = applyEvent(p, { type: "agent.progress", task_id: "t1", agent: "creative", message: "Generating the image", progress: 40 });
    expect(p.steps[0].state).toBe("done");
    expect(p.steps[2]).toMatchObject({ state: "running", detail: "Generating the image", progress: 40 });
    expect(overallPercent(p)).toBe(Math.round((100 + 0 + 40) / 3));
  });

  it("marks the running step failed with the error", () => {
    let p = applyEvent(startProgress("t1"), { type: "agent.started", task_id: "t1", agent: "content" });
    p = applyEvent(p, { type: "task.failed", task_id: "t1", error: "The content model is not running." });
    expect(p.finished).toBe(true);
    expect(p.error).toBe("The content model is not running.");
    expect(p.steps[1].state).toBe("failed");
  });

  it("completes every step when the task completes", () => {
    const p = applyEvent(startProgress("t1"), { type: "task.completed", task_id: "t1" });
    expect(p.steps.every((s) => s.state === "done")).toBe(true);
    expect(overallPercent(p)).toBe(100);
  });
});

describe("campaign result", () => {
  it("reads research, post and poster from the task", () => {
    const outcome = readCampaignResult({
      result: {
        agents: {
          research: { result: { topic: "t", summary: "s", sources: [{ title: "A", url: "https://a", domain: "a" }] } },
          content: { post_id: "p1", result: {} },
          creative: { result: { asset_id: "a1", post_id: "p1", headline: "H" } },
        },
      },
    });
    expect(outcome.postId).toBe("p1");
    expect(outcome.poster?.asset_id).toBe("a1");
    expect(outcome.research?.sources).toHaveLength(1);
  });

  it("copes with a failed task", () => {
    expect(readCampaignResult({ result: null })).toEqual({ research: null, postId: null, poster: null });
  });
});

describe("creative helpers", () => {
  it("builds asset URLs with workspace, format and download", () => {
    setApiWorkspace("w1");
    expect(assetUrl("a b", "jpg", true)).toBe("/api/v1/assets/a%20b/file?workspace=w1&format=jpg&download=true");
    setApiWorkspace(null);
    expect(assetUrl("a1")).toBe("/api/v1/assets/a1/file");
  });

  it("cleans brand colours", () => {
    expect(normalizeColors(["#ABC", "red", " #112233 ", "#1", "#000000", "#ffffff", "#123456"])).toEqual([
      "#aabbcc",
      "#112233",
      "#000000",
      "#ffffff",
    ]);
  });

  it("sends FormData without a JSON content type", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ success: true, data: {} })));
    vi.stubGlobal("fetch", fetchMock);
    const form = new FormData();
    form.append("file", new Blob(["x"]), "logo.png");
    await apiRequest("/workspaces/current/profile/logo", { method: "POST", body: form });
    const [, init] = fetchMock.mock.calls[0];
    expect(init.body).toBe(form);
    expect(init.headers["Content-Type"]).toBeUndefined();
  });

  it("has a Create route and admin-only model management", () => {
    expect(resolveRoute("/create").route.title).toBe("Create");
    expect(roleCan("editor", "manage_models")).toBe(false);
    expect(roleCan("admin", "manage_models")).toBe(true);
  });
});
