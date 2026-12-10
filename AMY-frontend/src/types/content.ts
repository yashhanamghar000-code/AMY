export type PostStatus =
  | "DRAFT"
  | "REVIEW"
  | "APPROVED"
  | "SCHEDULED"
  | "PUBLISHING"
  | "PUBLISHED"
  | "FAILED";

export interface Post {
  id: string;
  task_id?: string;
  topic?: string;
  status: PostStatus;
  title: string;
  hook: string;
  body: string;
  cta: string;
  hashtags: string[];
  keywords?: string[];
  visual_concept?: string;
  image_asset_id?: string | null;
  asset_path?: string | null;
  linkedin_post_id?: string | null;
  linkedin_url?: string | null;
  publish_error?: string | null;
  rejection_reason?: string | null;
  created_at: number | string;
  updated_at?: number | string;
}

export type PostEdit = Partial<
  Pick<Post, "title" | "hook" | "body" | "cta" | "hashtags" | "keywords" | "visual_concept">
>;

export interface ScheduledPost {
  id: string;
  post_id: string;
  post_title?: string;
  scheduled_at: string;
  status: "SCHEDULED" | "PUBLISHING" | "PUBLISHED" | "FAILED" | "CANCELLED";
  error?: string | null;
  created_at?: number | string;
}

export interface PublishResult {
  status: string;
  post_id?: string;
  linkedin_post_id?: string;
  linkedin_url?: string | null;
}
