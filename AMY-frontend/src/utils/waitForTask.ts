import { env } from "../config/env";
import { getTask } from "../services/api/tasks";
import { TERMINAL_TASK_STATUSES, type Task } from "../types/tasks";

/** Poll a task until it finishes (or the timeout passes). */
export async function waitForTask(taskId: string, timeoutMs = 180_000): Promise<Task> {
  const deadline = Date.now() + timeoutMs;
  for (;;) {
    const task = await getTask(taskId);
    if (TERMINAL_TASK_STATUSES.includes(task.status)) {
      return task;
    }
    if (Date.now() > deadline) {
      throw new Error("The task is taking longer than expected. Check back in a moment.");
    }
    await new Promise((resolve) => setTimeout(resolve, Math.min(env.taskPollIntervalMs, 1500)));
  }
}
