/** GET /standup: the daily summary built from the workspace's real records. */
export interface StandupSuggestion {
  id: string;
  text: string;
  command: string | null;
  link: string | null;
}

export interface Standup {
  date: string;
  timezone: string;
  summary: string;
  done: { tasks: number; by_type: Record<string, number>; published: number; failed: number };
  waiting: { review: number; approved: number; drafts: number; review_titles: string[] };
  today: { post_id: string; title: string; scheduled_at: string }[];
  suggestions: StandupSuggestion[];
}

/** GET /voice/status: where speech becomes text (no model details). */
export interface VoiceStatus {
  enabled: boolean;
  method: "server" | "browser";
  max_seconds: number;
}
