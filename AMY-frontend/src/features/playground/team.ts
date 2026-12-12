/**
 * AMY's team: one pixel worker for each real backend agent module
 * (app/agents/*) plus the post scheduler (app/scheduler). Each worker's
 * state changes only on that module's own real events:
 *
 *   agent.started / agent.progress / agent.completed  {agent: <id>}
 *   task.failed / task.cancelled (for the task the worker was running)
 *   post.scheduled / post.unscheduled / post.publish_failed  → scheduler
 *   post.published                                        → linkedin
 *
 * Nothing here runs on a timer except settling a finished worker back to
 * idle (done in AgentLiveContext), and nothing is invented.
 */

import type { TaskEvent } from "../../types/tasks";
import type { Look } from "./engine/sprites";

export type WorkerId = "research" | "competitor" | "keyword" | "content" | "creative" | "linkedin" | "scheduler";
export type WorkerMode = "idle" | "working" | "completed" | "error";

export interface WorkerInfo {
  id: WorkerId;
  name: string;
  /** Short tag shown above the character. */
  tag: string;
  role: string;
  /** What the worker is doing while its step runs. */
  doing: string;
  look: Look;
}

export interface WorkerState {
  mode: WorkerMode;
  taskId: string | null;
  message: string | null;
  progress: number | null;
  /** When the current mode started (epoch seconds), 0 = never. */
  since: number;
  error: string | null;
  /** Steps finished since the page opened. */
  finished: number;
}

export type TeamState = Record<WorkerId, WorkerState>;

const look = (shirt: string, hair: string, skin: string, style: Look["style"], extra: Partial<Look> = {}): Look => ({
  shirt,
  hair,
  skin,
  style,
  ...extra,
});

export const WORKERS: readonly WorkerInfo[] = [
  {
    id: "research",
    name: "Research Agent",
    tag: "research",
    role: "Trends & industry research",
    doing: "Researching the topic",
    look: look("#16a34a", "#1f2937", "#f1c27d", "short", { glasses: true }),
  },
  {
    id: "competitor",
    name: "Competitor Agent",
    tag: "competitor",
    role: "Competitor monitoring",
    doing: "Analyzing competitors",
    look: look("#ea580c", "#d4a64a", "#f6d3b0", "short"),
  },
  {
    id: "keyword",
    name: "Keyword Agent",
    tag: "keyword",
    role: "Keywords & hashtags",
    doing: "Finding keywords and hashtags",
    look: look("#7c3aed", "#2b1b12", "#c68642", "long"),
  },
  {
    id: "content",
    name: "Content Agent",
    tag: "content",
    role: "Writes the LinkedIn posts",
    doing: "Writing the post",
    look: look("#0d9488", "#6b3a1f", "#f1c27d", "long"),
  },
  {
    id: "creative",
    name: "Image Agent",
    tag: "image",
    role: "Designs post images",
    doing: "Designing the image",
    look: look("#db2777", "#111827", "#8d5524", "curly"),
  },
  {
    id: "linkedin",
    name: "LinkedIn Agent",
    tag: "linkedin",
    role: "Publishes to LinkedIn",
    doing: "Publishing to LinkedIn",
    look: look("#0a66c2", "#4a2c17", "#e0ac69", "short"),
  },
  {
    id: "scheduler",
    name: "Scheduler",
    tag: "scheduler",
    role: "Publishes scheduled posts on time",
    doing: "Handling the schedule",
    look: look("#ca8a04", "#9ca3af", "#f6d3b0", "bun", { glasses: true }),
  },
];

export const WORKER_IDS = WORKERS.map((w) => w.id);
export const WORKER_BY_ID = Object.fromEntries(WORKERS.map((w) => [w.id, w])) as Record<WorkerId, WorkerInfo>;

export function isWorkerId(value: unknown): value is WorkerId {
  return typeof value === "string" && value in WORKER_BY_ID;
}

const idle = (): WorkerState => ({ mode: "idle", taskId: null, message: null, progress: null, since: 0, error: null, finished: 0 });

export function createTeam(): TeamState {
  return Object.fromEntries(WORKER_IDS.map((id) => [id, idle()])) as TeamState;
}

const str = (value: unknown): string | null => (typeof value === "string" && value ? value : null);

function set(team: TeamState, id: WorkerId, patch: Partial<WorkerState>): TeamState {
  return { ...team, [id]: { ...team[id], ...patch } };
}

/** Applies one real event to the team. */
export function teamOnEvent(team: TeamState, event: TaskEvent & Record<string, unknown>, at: number): TeamState {
  const taskId = event.task_id ?? null;
  const progress = typeof event.progress === "number" ? event.progress : null;
  switch (event.type) {
    case "agent.started":
      if (!isWorkerId(event.agent)) return team;
      return set(team, event.agent, { mode: "working", taskId, message: null, progress: progress ?? 0, since: at, error: null });
    case "agent.progress": {
      if (!isWorkerId(event.agent)) return team;
      const w = team[event.agent];
      return set(team, event.agent, {
        mode: "working",
        taskId: taskId ?? w.taskId,
        message: str(event.message) ?? w.message,
        progress: progress ?? w.progress,
        since: w.mode === "working" ? w.since : at,
      });
    }
    case "agent.completed": {
      if (!isWorkerId(event.agent)) return team;
      const w = team[event.agent];
      return set(team, event.agent, { mode: "completed", message: null, progress: 100, since: at, finished: w.finished + 1 });
    }
    case "task.failed": {
      let next = team;
      for (const id of WORKER_IDS) {
        if (team[id].mode === "working" && team[id].taskId === taskId) {
          next = set(next, id, { mode: "error", error: str(event.error) ?? "The task failed.", since: at });
        }
      }
      return next;
    }
    case "task.cancelled": {
      let next = team;
      for (const id of WORKER_IDS) {
        if (team[id].mode === "working" && team[id].taskId === taskId) {
          next = set(next, id, { mode: "idle", message: "Task cancelled", since: at });
        }
      }
      return next;
    }
    case "post.scheduled":
      return set(team, "scheduler", {
        mode: "completed",
        message: "Post added to the schedule",
        since: at,
        error: null,
        finished: team.scheduler.finished + 1,
      });
    case "post.unscheduled":
      return set(team, "scheduler", { mode: "completed", message: "Scheduled post cancelled", since: at, error: null });
    case "post.publish_failed":
      return set(team, "scheduler", { mode: "error", error: str(event.error) ?? "Publishing failed.", since: at });
    case "post.published":
      return set(team, "linkedin", {
        mode: "completed",
        message: "Post published on LinkedIn",
        since: at,
        error: null,
        finished: team.linkedin.finished + 1,
      });
    default:
      return team;
  }
}

/** A finished worker goes back to idle (only if nothing newer happened). */
export function settleWorker(team: TeamState, id: WorkerId, since: number): TeamState {
  const w = team[id];
  return w.mode === "completed" && w.since === since ? set(team, id, { mode: "idle" }) : team;
}

/** Clears shown errors (all workers, or one). */
export function clearWorkerErrors(team: TeamState, id?: WorkerId): TeamState {
  let next = team;
  for (const wid of id ? [id] : WORKER_IDS) {
    if (team[wid].mode === "error") next = set(next, wid, { mode: "idle" });
  }
  return next;
}

/** What to show for a worker right now (its speech bubble): the real step message from
 * the latest `agent.progress` event when there is one, otherwise its generic job. */
export function workerActivity(info: WorkerInfo, w: WorkerState): string {
  switch (w.mode) {
    case "working": {
      const text = w.message ?? info.doing;
      return w.progress !== null && w.progress > 0 && w.progress < 100 ? `${text} · ${w.progress}%` : text;
    }
    case "completed":
      return w.message ?? "Step finished";
    case "error":
      return w.error ?? "Something went wrong";
    default:
      return "Waiting for work";
  }
}

export const WORKER_MODE_LABEL: Record<WorkerMode, string> = {
  idle: "Idle",
  working: "Working",
  completed: "Done",
  error: "Error",
};
