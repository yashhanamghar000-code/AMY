/**
 * Centralized HTTP client. Every backend call goes through `apiRequest`:
 * - base URL from env (VITE_API_BASE_URL)
 * - JSON encoding / decoding
 * - X-AMY-Client header (required by the backend for writes)
 * - request timeout via AbortController
 * - both backend error shapes normalized into `ApiError`
 */

import { env } from "../../config/env";
import type { ApiEnvelope, FastApiError } from "../../types/api";
import { ApiError } from "./errors";

export const CLIENT_HEADER = "X-AMY-Client";
const CLIENT_ID = "amy-frontend";

type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface RequestOptions {
  method?: HttpMethod;
  body?: unknown;
  signal?: AbortSignal;
  timeoutMs?: number;
}

function errorFromBody(status: number, body: unknown): ApiError {
  if (body && typeof body === "object") {
    const envelope = body as Partial<ApiEnvelope<unknown>> & Partial<FastApiError>;

    if (envelope.success === false && "error" in envelope && envelope.error) {
      return new ApiError(
        envelope.error.message,
        status,
        envelope.error.code,
        envelope.error.details
      );
    }

    if ("detail" in envelope) {
      const detail = envelope.detail;
      const message = typeof detail === "string" ? detail : "Request validation failed.";
      return new ApiError(message, status, `HTTP_${status}`, detail);
    }
  }

  return new ApiError(`Request failed with status ${status}.`, status, `HTTP_${status}`);
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, signal, timeoutMs = env.requestTimeoutMs } = options;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const onExternalAbort = () => controller.abort();
  signal?.addEventListener("abort", onExternalAbort);

  const headers: Record<string, string> = {
    Accept: "application/json",
    [CLIENT_HEADER]: CLIENT_ID,
  };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  let response: Response;

  try {
    response = await fetch(`${env.apiBaseUrl}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
  } catch (error) {
    const aborted = controller.signal.aborted && !signal?.aborted;
    throw new ApiError(
      aborted ? "The AMY backend did not respond in time." : "Cannot reach the AMY backend.",
      0,
      aborted ? "TIMEOUT" : "NETWORK_ERROR",
      error
    );
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", onExternalAbort);
  }

  let payload: unknown = null;
  const text = await response.text();
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      throw new ApiError("The AMY backend returned invalid JSON.", response.status, "BAD_JSON");
    }
  }

  const envelope = payload as ApiEnvelope<T> | null;

  if (!response.ok || !envelope || envelope.success !== true) {
    throw errorFromBody(response.status, payload);
  }

  return envelope.data;
}
