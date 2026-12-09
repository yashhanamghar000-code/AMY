import type { Task } from "../../types/tasks";
import { apiRequest } from "./client";

export function getTask(taskId: string, signal?: AbortSignal): Promise<Task> {
  return apiRequest<Task>(`/tasks/${encodeURIComponent(taskId)}`, { signal });
}

export function listTasks(): Promise<Task[]> {
  return apiRequest<Task[]>("/tasks");
}

export function cancelTask(taskId: string): Promise<Task> {
  return apiRequest<Task>(`/tasks/${encodeURIComponent(taskId)}/cancel`, { method: "POST" });
}
