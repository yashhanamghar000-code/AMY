import type { CommandAccepted } from "../../types/tasks";
import { apiRequest } from "./client";

/** The browser's IANA time zone (used when a command plans posts for dates). */
export function browserTimeZone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
}

export function sendCommand(message: string): Promise<CommandAccepted> {
  return apiRequest<CommandAccepted>("/amy/command", {
    method: "POST",
    body: { message, timezone: browserTimeZone() },
  });
}
