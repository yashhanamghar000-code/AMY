/**
 * Runtime configuration from Vite env variables (VITE_*).
 * Only public, non-secret values may live here: everything in a
 * frontend bundle is visible to the user. AI keys stay on the backend.
 */

function trimTrailingSlash(value: string): string {
  return value.endsWith("/") ? value.slice(0, -1) : value;
}

function defaultWebSocketUrl(): string {
  if (typeof window === "undefined") {
    return "ws://127.0.0.1:8000/ws";
  }

  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";

  return `${protocol}//${window.location.host}/ws`;
}

export const env = {
  /** Base URL of the versioned REST API, e.g. "/api/v1" or "https://amy.example.com/api/v1". */
  apiBaseUrl: trimTrailingSlash(
    import.meta.env.VITE_API_BASE_URL || "/api/v1"
  ),

  /** WebSocket endpoint for live task events. */
  wsUrl: import.meta.env.VITE_WS_URL || defaultWebSocketUrl(),

  /** Per-request timeout for REST calls. */
  requestTimeoutMs: Number(import.meta.env.VITE_REQUEST_TIMEOUT_MS || 30000),

  /** Fallback polling interval while a task is running. */
  taskPollIntervalMs: Number(import.meta.env.VITE_TASK_POLL_INTERVAL_MS || 2000),
} as const;
