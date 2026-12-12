/** Calendar autopilot, pillar rotation, posting times, recurring tasks, notifications (Group D). */

export interface AutopilotInput {
  weeks: number;
  /** 0 = Monday … 6 = Sunday */
  weekdays: number[];
  time: string;
  timezone: string;
  with_posters: boolean;
  background: "brand" | "ai";
  tone?: string;
}

export interface PlannedEntry {
  post_id: string;
  pillar: string;
  topic: string;
  planned_at: string;
  asset_id?: string | null;
}

export interface PlannedPost {
  id: string;
  title: string;
  status: string;
  pillar?: string | null;
  planned_at: string;
  scheduled_at?: string | null;
  image_asset_id?: string | null;
}

export interface PillarUsage {
  pillar: string;
  posts: number;
  last_used_at: number | null;
}

export interface PillarsResult {
  pillars: PillarUsage[];
  next: string[];
}

export interface TimeBucket {
  label: string;
  posts: number;
  avg_engagement: number;
}

export interface BestTimes {
  basis: "general" | "your_data";
  note: string;
  timezone: string;
  published_posts: number;
  measured_posts: number;
  needed: number;
  history: { weekday: string; posts: number }[];
  weekdays: TimeBucket[];
  times: TimeBucket[];
}

export interface PostMetricsInput {
  reactions: number;
  comments: number;
  reposts: number;
  impressions?: number;
}

export type Frequency = "daily" | "weekly" | "monthly";

export type RecurringAction = "command" | "content_plan" | "trend_scan" | "competitor_watch";

export interface RecurringInput {
  name?: string;
  action: RecurringAction;
  command?: string;
  plan?: { weekdays: number[]; time: string; with_posters: boolean; background: "brand" | "ai" };
  frequency: Frequency;
  weekday?: number;
  day?: number;
  time: string;
  timezone: string;
}

export interface RecurringRule extends RecurringInput {
  id: string;
  name: string;
  intent: string;
  status: "ACTIVE" | "PAUSED";
  next_run_at: string;
  last_run_at: string | null;
  last_task_id: string | null;
  last_error: string | null;
}

export interface AppNotification {
  id: string;
  type: string;
  title: string;
  body: string;
  link: string;
  post_id: string | null;
  created_at: number;
  read: boolean;
}

export interface NotificationList {
  items: AppNotification[];
  unread: number;
}
