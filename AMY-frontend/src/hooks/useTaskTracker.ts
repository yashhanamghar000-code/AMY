import { useEffect } from "react";

import { env } from "../config/env";
import { getTask } from "../services/api/tasks";
import { TERMINAL_TASK_STATUSES, type Task } from "../types/tasks";

/**
 * Polls a running task until it reaches a terminal status.
 * (Live WebSocket events also trigger an immediate re-check.)
 */
export function useTaskTracker(
  taskId: string | null,
  onFinished: (task: Task) => void,
  refreshKey = 0
) {
  useEffect(() => {
    if (!taskId) {
      return;
    }

    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let stopped = false;

    const check = async () => {
      try {
        const task = await getTask(taskId, controller.signal);
        if (TERMINAL_TASK_STATUSES.includes(task.status)) {
          stopped = true;
          onFinished(task);
          return;
        }
      } catch {
        // transient failure: keep polling
      }
      if (!stopped && !controller.signal.aborted) {
        timer = setTimeout(check, env.taskPollIntervalMs);
      }
    };

    void check();

    return () => {
      stopped = true;
      controller.abort();
      clearTimeout(timer);
    };
  }, [taskId, onFinished, refreshKey]);
}
