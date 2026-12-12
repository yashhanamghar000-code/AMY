import type {
  AutopilotInput,
  BestTimes,
  NotificationList,
  PillarsResult,
  PlannedPost,
  PostMetricsInput,
  RecurringInput,
  RecurringRule,
} from "../../types/planning";
import type { Post } from "../../types/content";
import { apiRequest } from "./client";

const id = encodeURIComponent;

/** Plan posts (+ posters) for the coming weeks. They wait for approval; nothing is published. */
export const startAutopilot = (input: AutopilotInput) =>
  apiRequest<{ task_id: string; posts: number }>("/calendar/autopilot", { method: "POST", body: input });

export const listPlanned = () => apiRequest<PlannedPost[]>("/calendar/planned");

export const getPillars = () => apiRequest<PillarsResult>("/calendar/pillars");

export const getBestTimes = (timezone: string) =>
  apiRequest<BestTimes>(`/calendar/best-times?timezone=${id(timezone)}`);

/** Results of a published post, typed in from LinkedIn. */
export const recordMetrics = (postId: string, metrics: PostMetricsInput) =>
  apiRequest<Post>(`/content/${id(postId)}/metrics`, { method: "POST", body: metrics });

export const listRecurring = () => apiRequest<RecurringRule[]>("/recurring");

export const createRecurring = (input: RecurringInput) =>
  apiRequest<RecurringRule>("/recurring", { method: "POST", body: input });

export const updateRecurring = (ruleId: string, changes: Partial<RecurringInput> & { status?: "ACTIVE" | "PAUSED" }) =>
  apiRequest<RecurringRule>(`/recurring/${id(ruleId)}`, { method: "PATCH", body: changes });

export const deleteRecurring = (ruleId: string) =>
  apiRequest<{ deleted: boolean }>(`/recurring/${id(ruleId)}`, { method: "DELETE" });

export const runRecurring = (ruleId: string) =>
  apiRequest<{ task_id: string }>(`/recurring/${id(ruleId)}/run`, { method: "POST" });

export const listNotifications = () => apiRequest<NotificationList>("/notifications");

export const markNotificationRead = (notificationId: string) =>
  apiRequest<{ read: boolean }>(`/notifications/${id(notificationId)}/read`, { method: "POST" });

export const markAllNotificationsRead = () =>
  apiRequest<{ marked: number }>("/notifications/read-all", { method: "POST" });
