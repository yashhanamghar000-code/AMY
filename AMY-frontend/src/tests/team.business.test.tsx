import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { resolveRoute } from "../app/routes";
import { ClientApprovalPage } from "../features/approve/ClientApprovalPage";
import { draftProfile } from "../features/settings/BrandsSettings";
import { formatDuration } from "../features/settings/UsageSettings";
import { apiRequest, BRAND_HEADER, setApiBrand, setApiWorkspace, WORKSPACE_HEADER } from "../services/api/client";
import { addComment, createApprovalLink, getMonthlyUsage } from "../services/api/team";

afterEach(() => {
  vi.unstubAllGlobals();
  setApiBrand(null);
  setApiWorkspace(null);
});

function stubFetch(data: unknown = {}) {
  const fetchMock = vi.fn(
    async (_url: string, _init: { body?: string; method?: string; headers?: Record<string, string> }) =>
      new Response(JSON.stringify({ success: true, data }), { status: 200 })
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("brand header", () => {
  it("is sent only with the current workspace", async () => {
    const fetchMock = stubFetch({});
    setApiWorkspace("ws-1");
    setApiBrand("brand-1");
    await apiRequest("/content");
    await apiRequest("/content", { workspaceId: "ws-2" });
    await apiRequest("/public/approvals/x", { workspaceId: null });
    const headers = fetchMock.mock.calls.map((c) => c[1].headers ?? {});
    expect(headers[0][BRAND_HEADER]).toBe("brand-1");
    expect(headers[0][WORKSPACE_HEADER]).toBe("ws-1");
    expect(headers[1][BRAND_HEADER]).toBeUndefined();
    expect(headers[2][BRAND_HEADER]).toBeUndefined();
    expect(headers[2][WORKSPACE_HEADER]).toBeUndefined();
  });
});

describe("team API", () => {
  it("calls comments, approval links and monthly usage", async () => {
    const fetchMock = stubFetch({});
    await addComment("p 1", "Nice");
    await createApprovalLink("p1", 3);
    await getMonthlyUsage(6);
    const calls = fetchMock.mock.calls;
    expect(calls[0][0]).toContain("/content/p%201/comments");
    expect(JSON.parse(calls[0][1].body ?? "")).toEqual({ text: "Nice" });
    expect(JSON.parse(calls[1][1].body ?? "")).toEqual({ days: 3 });
    expect(calls[2][0]).toContain("/workspaces/current/usage/monthly?months=6");
  });
});

describe("helpers", () => {
  it("keeps only filled-in brand fields", () => {
    expect(
      draftProfile({
        name: "Kids",
        company_name: " Acme Kids ",
        description: "",
        brand_voice: "",
        preferred_cta: "",
        target_audience: ["Parents", " "],
        content_pillars: [],
        preferred_hashtags: [],
        brand_colors: ["#ff0000"],
      })
    ).toEqual({ company_name: "Acme Kids", target_audience: ["Parents"], brand_colors: ["#ff0000"] });
  });

  it("formats GPU time", () => {
    expect(formatDuration(0)).toBe("—");
    expect(formatDuration(42)).toBe("42 s");
    expect(formatDuration(600)).toBe("10 min");
    expect(formatDuration(3900)).toBe("1 h 5 min");
  });

  it("serves the client page publicly", () => {
    const { route, params } = resolveRoute("/approve/abc.def");
    expect(route.public).toBe(true);
    expect(params).toEqual({ token: "abc.def" });
  });
});

describe("client approval page", () => {
  it("needs a comment to ask for changes and shows the result", async () => {
    const view = {
      company: "Acme Analytics",
      post: { title: "T", hook: "Big news", body: "Body text", cta: "", hashtags: ["#Retail"] },
      status: "REVIEW",
      has_poster: false,
      expires_at: 1_900_000_000,
      decision: null,
      reviewer_name: null,
      decided_at: null,
      can_decide: true,
    };
    const fetchMock = stubFetch(view);
    render(<ClientApprovalPage token="id.secret" />);
    expect(await screen.findByText("Big news")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Your name"), { target: { value: "Dana" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask for changes" }));
    expect(await screen.findByText("Tell the team what to change.")).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(1);

    fetchMock.mockImplementation(async () =>
      new Response(JSON.stringify({ success: true, data: { ...view, decision: "approve", reviewer_name: "Dana", can_decide: false } }))
    );
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(screen.getByText(/Dana approved this post/)).toBeTruthy());
    expect(JSON.parse(fetchMock.mock.calls[1][1].body ?? "")).toEqual({ decision: "approve", name: "Dana", comment: "" });
  });
});
