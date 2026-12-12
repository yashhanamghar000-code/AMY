export type PostStatus =
  | "DRAFT"
  | "REVIEW"
  | "APPROVED"
  | "SCHEDULED"
  | "PUBLISHING"
  | "PUBLISHED"
  | "FAILED";

/** Results typed in from LinkedIn for a published post. */
export interface PostMetrics {
  reactions: number;
  comments: number;
  reposts: number;
  impressions?: number;
  recorded_at?: number;
}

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
  brand_id?: string | null;
  carousel_asset_id?: string | null;
  angle?: string;
  sources_used?: string[];
  asset_path?: string | null;
  linkedin_post_id?: string | null;
  linkedin_url?: string | null;
  publish_error?: string | null;
  rejection_reason?: string | null;
  /** Calendar autopilot: content pillar and the date the post was planned for. */
  pillar?: string | null;
  planned_at?: string | null;
  scheduled_at?: string | null;
  published_at?: number | null;
  metrics?: PostMetrics | null;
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

export type Tone = "professional" | "friendly" | "bold" | "storytelling";

export interface WritingOptions {
  tones: { id: Tone; label: string; description: string }[];
  variation_styles: { id: string; label: string }[];
}

/** A suggested rewrite; nothing is saved until the user applies and saves it. */
export interface DraftText {
  hook: string;
  body: string;
  cta: string;
}

export interface Variation extends DraftText {
  style: "short" | "story" | "list";
  label: string;
}

export interface HookIdea {
  style: string;
  text: string;
}

export interface HashtagScore {
  tag: string;
  score: number;
  verdict: "keep" | "consider" | "replace";
  reasons: string[];
}

export interface HashtagReport {
  scores: HashtagScore[];
  suggestions: string[];
  advice: string[];
  /** States what the score is based on (no live reach data). */
  basis: string;
}

export interface CarouselAsset {
  id: string;
  asset_type: "carousel";
  pages: number;
  slides: { title: string; body: string }[];
  formats: string[];
}

export interface RepurposeInput {
  url?: string;
  text?: string;
  title?: string;
  count: number;
}
