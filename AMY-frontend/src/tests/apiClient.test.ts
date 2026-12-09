import { afterEach, describe, expect, it, vi } from "vitest";

import { apiRequest, CLIENT_HEADER } from "../services/api/client";
import { ApiError } from "../services/api/errors";

function mockFetch(status: number, body: unknown) {
  const fetchMock = vi.fn().mockResolvedValue(
    new Response(typeof body === "string" ? body : JSON.stringify(body), { status })
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe("apiRequest", () => {
  it("returns data from a success envelope and sends the client header", async () => {
    const fetchMock = mockFetch(200, { success: true, data: { ok: 1 } });

    await expect(apiRequest("/health")).resolves.toEqual({ ok: 1 });

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/health");
    expect(init.headers[CLIENT_HEADER]).toBeTruthy();
  });

  it("JSON-encodes bodies for POST", async () => {
    const fetchMock = mockFetch(200, { success: true, data: {} });

    await apiRequest("/amy/command", { method: "POST", body: { message: "hi" } });

    const [, init] = fetchMock.mock.calls[0];
    expect(init.method).toBe("POST");
    expect(init.body).toBe(JSON.stringify({ message: "hi" }));
    expect(init.headers["Content-Type"]).toBe("application/json");
  });

  it("normalizes AMY error envelopes", async () => {
    mockFetch(200, { success: false, error: { code: "EMPTY_COMMAND", message: "Command cannot be empty." } });

    await expect(apiRequest("/amy/command")).rejects.toMatchObject({
      code: "EMPTY_COMMAND",
      message: "Command cannot be empty.",
    });
  });

  it("normalizes FastAPI detail errors", async () => {
    mockFetch(404, { detail: "Task not found." });

    const error = (await apiRequest("/tasks/x").catch((e: unknown) => e)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(404);
    expect(error.message).toBe("Task not found.");
  });

  it("reports network failures with status 0", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    const error = (await apiRequest("/health").catch((e: unknown) => e)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(0);
    expect(error.code).toBe("NETWORK_ERROR");
  });
});
