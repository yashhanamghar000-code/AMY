/**
 * Live task events from the backend /ws endpoint, with automatic reconnect.
 * Returns a disposer that closes the socket for good.
 */

import { env } from "../../config/env";
import type { TaskEvent } from "../../types/tasks";

export interface EventSocketOptions {
  url?: string;
  onEvent: (event: TaskEvent) => void;
  onStatusChange?: (connected: boolean) => void;
  maxDelayMs?: number;
}

/** The /ws URL for one workspace (the session cookie authenticates it). */
export function workspaceSocketUrl(workspaceId: string | null, base: string = env.wsUrl): string {
  if (!workspaceId) {
    return base;
  }
  return `${base}${base.includes("?") ? "&" : "?"}workspace=${encodeURIComponent(workspaceId)}`;
}

export function connectEventSocket(options: EventSocketOptions): () => void {
  const { url = env.wsUrl, onEvent, onStatusChange, maxDelayMs = 30000 } = options;

  let socket: WebSocket | null = null;
  let attempts = 0;
  let closed = false;
  let retryTimer: ReturnType<typeof setTimeout> | undefined;

  const open = () => {
    if (closed || typeof WebSocket === "undefined") {
      return;
    }

    socket = new WebSocket(url);

    socket.onopen = () => {
      attempts = 0;
      onStatusChange?.(true);
    };

    socket.onmessage = (message) => {
      try {
        onEvent(JSON.parse(message.data as string) as TaskEvent);
      } catch {
        // ignore malformed frames
      }
    };

    socket.onclose = () => {
      onStatusChange?.(false);
      if (closed) {
        return;
      }
      attempts += 1;
      const delay = Math.min(1000 * 2 ** attempts, maxDelayMs);
      retryTimer = setTimeout(open, delay);
    };
  };

  open();

  return () => {
    closed = true;
    clearTimeout(retryTimer);
    socket?.close();
  };
}
