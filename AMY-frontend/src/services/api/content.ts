import type { Post, PostEdit, PostStatus, PublishResult, ScheduledPost } from "../../types/content";
import { apiRequest } from "./client";

const post = (id: string) => `/content/${encodeURIComponent(id)}`;

export const listPosts = (status?: PostStatus) =>
  apiRequest<Post[]>(status ? `/content?status=${encodeURIComponent(status)}` : "/content");

export const getPost = (id: string) => apiRequest<Post>(post(id));

export const generatePost = (topic: string) =>
  apiRequest<{ task_id: string }>("/content/generate", { method: "POST", body: { topic } });

export const editPost = (id: string, changes: PostEdit) =>
  apiRequest<Post>(post(id), { method: "PATCH", body: changes });

export const deletePost = (id: string) => apiRequest<unknown>(post(id), { method: "DELETE" });

export const submitForReview = (id: string) => apiRequest<Post>(`${post(id)}/review`, { method: "POST" });

export const approvePost = (id: string) => apiRequest<Post>(`${post(id)}/approve`, { method: "POST" });

export const rejectPost = (id: string, reason: string) =>
  apiRequest<Post>(`${post(id)}/reject`, { method: "POST", body: { reason } });

export const publishPost = (id: string) =>
  apiRequest<PublishResult>(`/linkedin/publish/${encodeURIComponent(id)}`, { method: "POST" });

export const listScheduled = () => apiRequest<ScheduledPost[]>("/calendar");

export const schedulePost = (postId: string, scheduledAt: Date) =>
  apiRequest<ScheduledPost>("/calendar/schedule", {
    method: "POST",
    body: { post_id: postId, scheduled_at: scheduledAt.toISOString() },
  });

export const cancelScheduled = (id: string) =>
  apiRequest<ScheduledPost>(`/calendar/${encodeURIComponent(id)}/cancel`, { method: "POST" });

export const createImage = (postId: string) =>
  apiRequest<{ task_id: string }>("/creative/generate", { method: "POST", body: { post_id: postId } });
