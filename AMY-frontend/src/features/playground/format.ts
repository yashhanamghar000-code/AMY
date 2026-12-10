export function clock(seconds: number): string {
  return new Date(seconds * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function ago(seconds: number | null, now = Date.now() / 1000): string {
  if (seconds === null) return "";
  const s = Math.max(0, Math.round(now - seconds));
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return new Date(seconds * 1000).toLocaleDateString();
}

export const STATUS_TEXT: Record<string, string> = {
  CREATED: "Received",
  QUEUED: "Queued",
  RUNNING: "Running",
  WAITING_FOR_INPUT: "Waiting for input",
  WAITING_FOR_APPROVAL: "Waiting for approval",
  SCHEDULED: "Scheduled",
  COMPLETED: "Completed",
  FAILED: "Failed",
  CANCEL_REQUESTED: "Stopping",
  CANCELLED: "Cancelled",
};
