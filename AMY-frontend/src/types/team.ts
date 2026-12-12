export interface BrandProfile {
  company_name?: string;
  description?: string;
  brand_voice?: string;
  target_audience?: string[];
  content_pillars?: string[];
  preferred_hashtags?: string[];
  preferred_cta?: string;
  brand_colors?: string[];
  visual_style?: string;
  website?: string;
}

export interface Brand {
  id: string;
  name: string;
  profile: BrandProfile;
  created_at: number;
}

export interface PostComment {
  id: string;
  post_id: string;
  author_id: string | null;
  author_name: string;
  source: "team" | "client";
  text: string;
  resolved: boolean;
  created_at: number;
}

export interface ApprovalLink {
  id: string;
  post_id: string;
  expires_at: number;
  created_at: number;
  revoked: boolean;
  decision: "approve" | "changes" | null;
  reviewer_name: string | null;
  decided_at: number | null;
  active: boolean;
  /** Only in the response that created the link. */
  path?: string;
}

export interface ClientApprovalView {
  company: string;
  post: { title: string; hook: string; body: string; cta: string; hashtags: string[] };
  status: string;
  has_poster: boolean;
  expires_at: number;
  decision: "approve" | "changes" | null;
  reviewer_name: string | null;
  decided_at: number | null;
  can_decide: boolean;
}

export interface UsageMonth {
  period: string;
  posts: number;
  ai_runs: number;
  scheduled_posts: number;
  images: number;
  gpu_text_seconds: number;
  gpu_image_seconds: number;
}

export interface MonthlyUsage {
  months: UsageMonth[];
  limits: { ai_runs: number | null; scheduled_posts: number | null };
  plan: string;
  note: string;
}
