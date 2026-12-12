export type TaskStatus =
  | "CREATED"
  | "QUEUED"
  | "RUNNING"
  | "WAITING_FOR_INPUT"
  | "WAITING_FOR_APPROVAL"
  | "SCHEDULED"
  | "COMPLETED"
  | "FAILED"
  | "CANCEL_REQUESTED"
  | "CANCELLED";

export const TERMINAL_TASK_STATUSES: readonly TaskStatus[] = [
  "COMPLETED",
  "FAILED",
  "CANCELLED",
];

export type Intent =
  | "RESEARCH"
  | "COMPETITOR_RESEARCH"
  | "KEYWORD_RESEARCH"
  | "CONTENT_GENERATION"
  | "CREATIVE_GENERATION"
  | "LINKEDIN_PUBLISH"
  | "LINKEDIN_SCHEDULE"
  | "CAMPAIGN"
  | "CONTENT_PLAN"
  | "TREND_SCAN"
  | "COMPETITOR_WATCH"
  | "GENERAL";

export interface Task {
  id: string;
  command: string;
  task_type: string;
  status: TaskStatus;
  progress?: number;
  result?: unknown;
  error?: string | null;
  created_at?: number;
  updated_at?: number;
}

/** Response of POST /amy/command. */
export interface CommandAccepted {
  task_id: string;
  intent: Intent;
  status: string;
  message: string;
}

/** Events broadcast on the /ws channel. */
export interface TaskEvent {
  type: string;
  task_id?: string;
  intent?: Intent;
  agent?: string;
  progress?: number;
  message?: string;
  error?: string;
}
