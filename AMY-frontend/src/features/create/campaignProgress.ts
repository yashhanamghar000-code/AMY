/**
 * Step-by-step progress of a campaign task (research -> post -> poster),
 * built only from real WebSocket events of that task.
 */

import type { TaskEvent } from "../../types/tasks";

export type StepState = "waiting" | "running" | "done" | "failed";

export interface Step {
  agent: string;
  label: string;
  state: StepState;
  /** Latest message from the agent (e.g. "Generating the background image…"). */
  detail: string;
  progress: number;
}

export interface CampaignProgress {
  taskId: string | null;
  steps: Step[];
  finished: boolean;
  error: string;
}

export const CAMPAIGN_STEPS: readonly { agent: string; label: string }[] = [
  { agent: "research", label: "Research the topic" },
  { agent: "content", label: "Write the post" },
  { agent: "creative", label: "Create the poster" },
];

export function startProgress(taskId: string | null): CampaignProgress {
  return {
    taskId,
    finished: false,
    error: "",
    steps: CAMPAIGN_STEPS.map((s) => ({ ...s, state: "waiting", detail: "", progress: 0 })),
  };
}

function updateStep(progress: CampaignProgress, agent: string, change: Partial<Step>): CampaignProgress {
  return {
    ...progress,
    steps: progress.steps.map((step) => (step.agent === agent ? { ...step, ...change } : step)),
  };
}

export function applyEvent(progress: CampaignProgress, event: TaskEvent): CampaignProgress {
  if (!progress.taskId || event.task_id !== progress.taskId) {
    return progress;
  }
  const step = progress.steps.find((s) => s.agent === event.agent);

  switch (event.type) {
    case "agent.started":
      return step ? updateStep(progress, step.agent, { state: "running", progress: 5 }) : progress;
    case "agent.progress":
      if (!step || step.state === "done") return progress;
      return updateStep(progress, step.agent, {
        state: "running",
        detail: event.message ?? step.detail,
        progress: Math.max(step.progress, event.progress ?? 0),
      });
    case "agent.completed":
      return step ? updateStep(progress, step.agent, { state: "done", progress: 100, detail: "" }) : progress;
    case "task.completed":
      return {
        ...progress,
        finished: true,
        steps: progress.steps.map((s) => (s.state === "failed" ? s : { ...s, state: "done", progress: 100 })),
      };
    case "task.failed":
    case "task.cancelled":
      return {
        ...progress,
        finished: true,
        error: event.error || (event.type === "task.cancelled" ? "The task was cancelled." : "Something went wrong."),
        steps: progress.steps.map((s) => (s.state === "running" ? { ...s, state: "failed" } : s)),
      };
    default:
      return progress;
  }
}

/** Overall percentage for the progress bar. */
export function overallPercent(progress: CampaignProgress): number {
  const total = progress.steps.reduce((sum, s) => sum + (s.state === "done" ? 100 : s.progress), 0);
  return Math.round(total / progress.steps.length);
}
