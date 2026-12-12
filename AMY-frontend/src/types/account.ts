export type Role = "owner" | "admin" | "editor" | "viewer";

export interface User {
  id: string;
  email: string;
  full_name: string;
  has_password: boolean;
  created_at: string | null;
}

export interface WorkspaceSummary {
  id: string;
  name: string;
  slug: string;
  plan: string;
  plan_status: string;
  onboarding_completed: boolean;
  role: Role;
}

export interface Session {
  user: User;
  workspaces: WorkspaceSummary[];
}

export interface AuthConfig {
  allow_signup: boolean;
  google_enabled: boolean;
  mock_mode: boolean;
}

export interface CompanyProfile {
  company_name: string;
  website: string;
  industry: string;
  description: string;
  brand_voice: string;
  preferred_cta: string;
  visual_style: string;
  language: string;
  region: string;
  target_audience: string[];
  services: string[];
  content_pillars: string[];
  preferred_hashtags: string[];
  topics_to_avoid: string[];
  competitors: string[];
  /** Brand colours for posters (#rrggbb, up to 4). */
  brand_colors: string[];
  /** Uploaded logo (asset id), set via the logo endpoints only. */
  logo_asset_id: string;
  /** Short phrases that sound like the brand (from "Learn our voice"). */
  voice_examples: string[];
}

/** POST /workspaces/current/profile/voice: a proposal, nothing saved. */
export interface VoiceProposal {
  summary: string;
  do: string[];
  dont: string[];
  example_phrases: string[];
  stats: Record<string, number | boolean>;
  /** Ready-to-save text for the brand voice field. */
  brand_voice: string;
}

export interface ProfileResponse {
  profile: CompanyProfile;
  missing: string[];
  onboarding_completed?: boolean;
}

export interface Member {
  user_id: string;
  email: string;
  full_name: string;
  role: Role;
  joined_at: string | null;
}

export interface Invitation {
  id: string;
  email: string;
  role: Role;
  expires_at: string;
  expired: boolean;
}

export interface CreatedInvitation {
  id: string;
  email: string;
  role: Role;
  email_sent: boolean;
  invite_link: string;
}

export interface InvitationPreview {
  workspace_name: string;
  email: string;
  role: Role;
  expired: boolean;
  accepted: boolean;
}

export interface Plan {
  key: string;
  name: string;
  ai_runs_per_month: number | null;
  members: number | null;
  owned_workspaces: number | null;
  scheduled_posts: number | null;
  features: string[];
}

export interface UsageMeter {
  used: number;
  limit: number | null;
}

export interface UsageSummary {
  plan: Plan;
  plan_status: string;
  period: string;
  usage: Record<"ai_runs" | "scheduled_posts" | "members", UsageMeter>;
}

export interface PlansResponse {
  plans: Plan[];
  billing_enabled: boolean;
  dev_plan_switch: boolean;
}

export interface AuditEntry {
  id: string;
  action: string;
  target: string | null;
  user_id: string | null;
  user_email: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface LinkedInStatus {
  connected: boolean;
  provider?: string;
  account_id?: string;
  display_name?: string;
  account_type?: string;
  connected_at?: string | null;
  expires_at?: string | null;
  mock_mode: boolean;
  oauth_configured: boolean;
}
