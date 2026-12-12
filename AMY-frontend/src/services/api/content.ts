import type {
  CarouselAsset,
  DraftText,
  HashtagReport,
  HookIdea,
  Post,
  PostEdit,
  PostStatus,
  PublishResult,
  RepurposeInput,
  ScheduledPost,
  Tone,
  Variation,
  WritingOptions,
} from "../../types/content";
import { apiRequest } from "./client";

const post = (id: string) => `/content/${encodeURIComponent(id)}`;

/** ``brand``: only posts of that brand (agencies). */
export const listPosts = (status?: PostStatus, brand?: string) => {
  const params = new URLSearchParams();
  if (status) params.set("status", status);
  if (brand) params.set("brand", brand);
  const query = params.toString();
  return apiRequest<Post[]>(query ? `/content?${query}` : "/content");
};

export const getPost = (id: string) => apiRequest<Post>(post(id));

export const generatePost = (topic: string, tone?: Tone) =>
  apiRequest<{ task_id: string }>("/content/generate", {
    method: "POST",
    body: tone ? { topic, tone } : { topic },
  });

export const getWritingOptions = () => apiRequest<WritingOptions>("/content/tools/options");

export const getVariations = (id: string, tone?: Tone) =>
  apiRequest<Variation[]>(`${post(id)}/variations`, { method: "POST", body: tone ? { tone } : {} });

export const rewriteTone = (id: string, tone: Tone) =>
  apiRequest<DraftText & { tone: Tone }>(`${post(id)}/rewrite`, { method: "POST", body: { tone } });

export const getHooks = (id: string) => apiRequest<HookIdea[]>(`${post(id)}/hooks`, { method: "POST" });

export const scoreHashtags = (id: string, tags?: string[]) =>
  apiRequest<HashtagReport>(`${post(id)}/hashtags/score`, { method: "POST", body: tags ? { tags } : {} });

export const createCarousel = (id: string, slides = 6) =>
  apiRequest<CarouselAsset>(`${post(id)}/carousel`, { method: "POST", body: { slides } });

/** Article (web address or pasted text) -> several draft posts. */
export const repurposeArticle = (input: RepurposeInput) =>
  apiRequest<Post[]>("/content/repurpose", { method: "POST", body: input });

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
