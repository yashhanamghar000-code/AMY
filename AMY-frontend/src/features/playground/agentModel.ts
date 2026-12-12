/**
 * Live model of AMY and her team, built only from real data:
 * the task list (GET /tasks) and the events streamed on /ws.
 *
 * AMY (the orchestrator) runs one pipeline per task; inside it a
 * specialist agent module (research, content, creative …) does each
 * step and reports `agent.*` events. AMY's own state is derived here;
 * each specialist's state lives in `team` (see team.ts).
 */

import type { Task, TaskEvent, TaskStatus } from "../../types/tasks";
import { clearWorkerErrors, createTeam, isWorkerId, settleWorker, teamOnEvent, WORKER_BY_ID, type TeamState, type WorkerId } from "./team";

export type AgentMode = "idle" | "thinking" | "working" | "completed" | "error";

export interface LiveTask {
  id: string;
  command: string;
  intent: string | null;
  status: TaskStatus;
  progress: number | null;
  error: string | null;
  skill: string | null;
  skillActive: boolean;
  message: string | null;
  createdAt: number | null;
  updatedAt: number | null;
  postId: string | null;
  /** True once a live event was seen for it (false: known only from GET /tasks). */
  live: boolean;
}

export type FeedKind = "received" | "started" | "skill" | "progress" | "done" | "failed" | "cancelled" | "post";

export interface FeedItem {
  id: number;
  at: number;
  kind: FeedKind;
  title: string;
  detail: string | null;
  taskId: string | null;
  event: TaskEvent & Record<string, unknown>;
}

export interface AgentLiveState {
  connected: boolean;
  loaded: boolean;
  tasks: Record<string, LiveTask>;
  /** Task ids, oldest first. */
  order: string[];
  feed: FeedItem[];
  /** Task whose completion is being shown (cleared by `completed/settle`). */
  celebrating: string | null;
  /** Failed task being shown (cleared by `error/dismiss` or a new task). */
  failure: string | null;
  lastCompletedId: string | null;
  /** Bumped on real post.* events (the publish beacon reacts). */
  postSignal: { at: number; ok: boolean } | null;
  /** Bumped on task.created (the inbox pad reacts). */
  receivedSignal: number;
  /** One entry per specialist agent module (real agent.* / post.* events). */
  team: TeamState;
}

export type AgentLiveAction =
  | { type: "tasks/loaded"; tasks: Task[] }
  | { type: "task/update"; task: Task }
  | { type: "event"; event: TaskEvent; at: number }
  | { type: "connection"; connected: boolean }
  | { type: "completed/settle"; taskId: string }
  | { type: "error/dismiss" }
  | { type: "worker/settle"; id: WorkerId; since: number }
  | { type: "worker/clear"; id: WorkerId };

const ACTIVE: readonly TaskStatus[] = ["CREATED", "QUEUED", "RUNNING", "WAITING_FOR_INPUT", "CANCEL_REQUESTED"];
const FEED_LIMIT = 80;

export const SKILL_LABEL: Record<string, string> = {
  research: "Research",
  competitor: "Competitor analysis",
  keyword: "Keywords",
  content: "Writing",
  creative: "Image design",
  linkedin: "LinkedIn publishing",
};

export const INTENT_LABEL: Record<string, string> = {
  RESEARCH: "Research",
  COMPETITOR_RESEARCH: "Competitor research",
  KEYWORD_RESEARCH: "Keyword research",
  CONTENT_GENERATION: "Write a post",
  CREATIVE_GENERATION: "Create an image",
  LINKEDIN_PUBLISH: "Publish",
  LINKEDIN_SCHEDULE: "Schedule",
  CAMPAIGN: "Research, post & poster",
  CONTENT_PLAN: "Plan posts",
  TREND_SCAN: "Trend radar",
  COMPETITOR_WATCH: "Competitor watch",
  GENERAL: "General request",
};

/** What AMY is doing while a skill step runs. */
export const SKILL_ACTIVITY: Record<string, string> = {
  research: "Researching the topic",
  competitor: "Analyzing competitors",
  keyword: "Finding keywords and hashtags",
  content: "Writing the post",
  creative: "Designing the image",
  linkedin: "Publishing to LinkedIn",
};

export const skillLabel = (skill: string | null | undefined) => (skill ? SKILL_LABEL[skill] ?? skill : null);
/** "Content Agent" for a backend agent id. */
export const agentName = (agent: string | null | undefined) =>
  isWorkerId(agent) ? WORKER_BY_ID[agent].name : agent ? `${agent} agent` : "An agent";
export const intentLabel = (intent: string | null | undefined) => (intent ? INTENT_LABEL[intent] ?? intent : null);

export function createAgentLiveState(): AgentLiveState {
  return {
    connected: false,
    loaded: false,
    tasks: {},
    order: [],
    feed: [],
    celebrating: null,
    failure: null,
    lastCompletedId: null,
    postSignal: null,
    receivedSignal: 0,
    team: createTeam(),
  };
}

function seconds(value: unknown): number | null {
  if (typeof value === "number") return value;
  if (typeof value === "string") {
    const ms = Date.parse(value);
    return Number.isNaN(ms) ? null : ms / 1000;
  }
  return null;
}

/** post_id from a finished task's result ({intent, agents: {content: {post_id}}}). */
export function postIdOf(result: unknown): string | null {
  if (!result || typeof result !== "object") return null;
  const agents = (result as { agents?: Record<string, unknown> }).agents;
  if (!agents || typeof agents !== "object") return null;
  for (const step of Object.values(agents)) {
    const id = step && typeof step === "object" ? (step as { post_id?: unknown }).post_id : null;
    if (typeof id === "string" && id) return id;
  }
  return null;
}

function fromTask(task: Task, previous?: LiveTask): LiveTask {
  const running = task.status === "RUNNING";
  return {
    id: task.id,
    command: task.command || previous?.command || "",
    intent: task.task_type || previous?.intent || null,
    status: task.status,
    progress: typeof task.progress === "number" ? task.progress : previous?.progress ?? null,
    error: task.error ?? previous?.error ?? null,
    skill: previous?.skill ?? null,
    skillActive: running ? previous?.skillActive ?? false : false,
    message: previous?.message ?? null,
    createdAt: seconds(task.created_at) ?? previous?.createdAt ?? null,
    updatedAt: seconds(task.updated_at) ?? previous?.updatedAt ?? null,
    postId: postIdOf(task.result) ?? previous?.postId ?? null,
    live: previous?.live ?? false,
  };
}

function blank(id: string): LiveTask {
  return {
    id,
    command: "",
    intent: null,
    status: "QUEUED",
    progress: null,
    error: null,
    skill: null,
    skillActive: false,
    message: null,
    createdAt: null,
    updatedAt: null,
    postId: null,
    live: true,
  };
}

function upsert(state: AgentLiveState, task: LiveTask): AgentLiveState {
  const exists = task.id in state.tasks;
  return {
    ...state,
    tasks: { ...state.tasks, [task.id]: task },
    order: exists ? state.order : [...state.order, task.id],
  };
}

let feedSeq = 0;
function feed(state: AgentLiveState, item: Omit<FeedItem, "id">): AgentLiveState {
  feedSeq += 1;
  return { ...state, feed: [{ ...item, id: feedSeq }, ...state.feed].slice(0, FEED_LIMIT) };
}

const str = (value: unknown): string | null => (typeof value === "string" && value ? value : null);

export function agentLiveReducer(state: AgentLiveState, action: AgentLiveAction): AgentLiveState {
  switch (action.type) {
    case "connection":
      return { ...state, connected: action.connected };

    case "tasks/loaded": {
      let next: AgentLiveState = { ...state, loaded: true };
      for (const task of action.tasks) {
        next = upsert(next, fromTask(task, next.tasks[task.id]));
      }
      if (!next.lastCompletedId) {
        const done = [...next.order].reverse().find((id) => next.tasks[id].status === "COMPLETED");
        next = { ...next, lastCompletedId: done ?? null };
      }
      return next;
    }

    case "task/update": {
      const before = state.tasks[action.task.id];
      let next = upsert(state, fromTask(action.task, before));
      const wasActive = !before || ACTIVE.includes(before.status);
      if (wasActive && action.task.status === "COMPLETED") {
        next = { ...next, lastCompletedId: action.task.id, celebrating: action.task.id };
      }
      if (wasActive && action.task.status === "FAILED") {
        next = { ...next, failure: action.task.id };
      }
      return next;
    }

    case "completed/settle":
      return state.celebrating === action.taskId ? { ...state, celebrating: null } : state;

    case "error/dismiss":
      return { ...state, failure: null, team: clearWorkerErrors(state.team) };

    case "worker/settle":
      return { ...state, team: settleWorker(state.team, action.id, action.since) };

    case "worker/clear":
      return { ...state, team: clearWorkerErrors(state.team, action.id) };

    case "event": {
      const event = action.event as TaskEvent & Record<string, unknown>;
      const next = applyEvent(state, event, action.at);
      return { ...next, team: teamOnEvent(state.team, event, action.at) };
    }

    default:
      return state;
  }
}

function applyEvent(state: AgentLiveState, event: TaskEvent & Record<string, unknown>, at: number): AgentLiveState {
  const id = event.task_id ?? null;
  const base = { at, taskId: id, event };
  const known = id ? state.tasks[id] : undefined;
  const task = id ? (known ? { ...known, live: true } : blank(id)) : null;
  const progress = typeof event.progress === "number" ? event.progress : task?.progress ?? null;

  switch (event.type) {
    case "task.created": {
      if (!task) return state;
      const command = str(event.command) ?? task.command;
      let next = upsert(state, { ...task, command, intent: event.intent ?? task.intent, status: "QUEUED", progress: 0 });
      next = { ...next, failure: null, receivedSignal: next.receivedSignal + 1 };
      return feed(next, { ...base, kind: "received", title: "Task received", detail: command || null });
    }
    case "task.started": {
      if (!task) return state;
      const next = upsert(state, { ...task, intent: event.intent ?? task.intent, status: "RUNNING", progress, live: true });
      return feed({ ...next, failure: null }, {
        ...base,
        kind: "started",
        title: "Task started",
        detail: intentLabel(event.intent ?? task.intent) ?? "Analyzing instructions",
      });
    }
    case "agent.started": {
      if (!task) return state;
      const next = upsert(state, { ...task, status: "RUNNING", skill: event.agent ?? task.skill, skillActive: true, progress, message: null });
      return feed(next, { ...base, kind: "skill", title: `${agentName(event.agent)} started`, detail: isWorkerId(event.agent) ? WORKER_BY_ID[event.agent].doing : null });
    }
    case "agent.progress": {
      if (!task) return state;
      const message = event.message ?? task.message;
      const next = upsert(state, { ...task, status: "RUNNING", skill: event.agent ?? task.skill, progress, message });
      return feed(next, { ...base, kind: "progress", title: message ?? "Processing", detail: progress !== null ? `${progress}%` : null });
    }
    case "agent.completed": {
      if (!task) return state;
      const next = upsert(state, { ...task, skillActive: false, progress });
      return feed(next, { ...base, kind: "progress", title: `${agentName(event.agent)} finished`, detail: null });
    }
    case "task.completed": {
      if (!task) return state;
      const postId = postIdOf({ agents: event.result }) ?? task.postId;
      const next = upsert(state, { ...task, status: "COMPLETED", progress: 100, skillActive: false, postId });
      return feed(
        { ...next, celebrating: task.id, lastCompletedId: task.id, failure: null },
        { ...base, kind: "done", title: "Task completed", detail: task.command || intentLabel(task.intent) }
      );
    }
    case "task.failed": {
      if (!task) return state;
      const error = str(event.error) ?? "The task failed.";
      const next = upsert(state, { ...task, status: "FAILED", skillActive: false, error });
      return feed({ ...next, failure: task.id }, { ...base, kind: "failed", title: "Error encountered", detail: error });
    }
    case "task.cancelled": {
      if (!task) return state;
      const next = upsert(state, { ...task, status: "CANCELLED", skillActive: false });
      return feed(next, { ...base, kind: "cancelled", title: "Task cancelled", detail: task.command || null });
    }
    case "post.published":
      return feed({ ...state, postSignal: { at, ok: true } }, { ...base, kind: "post", title: "Post published on LinkedIn", detail: null });
    case "post.publish_failed":
      return feed(
        { ...state, postSignal: { at, ok: false } },
        { ...base, kind: "failed", title: "Scheduled publish failed", detail: str(event.error) }
      );
    case "post.scheduled":
      return feed(state, { ...base, kind: "post", title: "Post scheduled", detail: null });
    case "post.unscheduled":
      return feed(state, { ...base, kind: "post", title: "Schedule cancelled", detail: null });
    default:
      return state; // connection.ready, pong, …
  }
}

/* ------------------------------------------------------------------ */
/* Derived view                                                        */
/* ------------------------------------------------------------------ */

export interface AgentView {
  mode: AgentMode;
  current: LiveTask | null;
  /** Other active tasks waiting behind the current one. */
  queued: number;
  activity: string;
  lastCompleted: LiveTask | null;
  failure: LiveTask | null;
}

export function isActive(task: LiveTask): boolean {
  return ACTIVE.includes(task.status);
}

export function deriveView(state: AgentLiveState): AgentView {
  const active = state.order.map((id) => state.tasks[id]).filter(isActive);
  const running = active.filter((t) => t.status === "RUNNING");
  const current = running[running.length - 1] ?? active[active.length - 1] ?? null;
  const lastCompleted = state.lastCompletedId ? state.tasks[state.lastCompletedId] ?? null : null;
  const failure = state.failure ? state.tasks[state.failure] ?? null : null;
  const queued = Math.max(0, active.length - (current ? 1 : 0));

  if (current) {
    const view = (mode: AgentMode, activity: string): AgentView => ({ mode, current, queued, activity, lastCompleted, failure });
    if (current.status === "RUNNING") {
      if (current.skillActive) {
        return view("working", `Supervising the ${agentName(current.skill)}`);
      }
      if (current.skill) {
        return view("thinking", "Planning the next step");
      }
      // No step event yet: just started (thinking), or the page opened mid-task.
      return current.live ? view("thinking", "Analyzing instructions") : view("working", "Processing your request");
    }
    return view("thinking", current.status === "CANCEL_REQUESTED" ? "Stopping the task" : "Analyzing instructions");
  }
  if (failure) {
    return { mode: "error", current: null, queued, activity: failure.error ?? "The task failed.", lastCompleted, failure };
  }
  if (state.celebrating) {
    return { mode: "completed", current: null, queued, activity: "Result saved", lastCompleted, failure };
  }
  return { mode: "idle", current: null, queued, activity: "Waiting for a task", lastCompleted, failure };
}

export const MODE_LABEL: Record<AgentMode, string> = {
  idle: "Idle",
  thinking: "Thinking",
  working: "Working",
  completed: "Task completed",
  error: "Error",
};
