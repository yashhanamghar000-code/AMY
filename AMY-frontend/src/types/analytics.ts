export interface PostMetricsSummary {
  reactions: number | null;
  comments: number | null;
  reposts: number | null;
  impressions: number | null;
}

export interface AnalyticsPostRow {
  id: string;
  title: string;
  status: string;
  published_at: number | string | null;
  image_asset_id: string | null;
  layout: string | null;
  metrics: PostMetricsSummary | null;
  engagement: number | null;
  engagement_rate: number | null;
}

export interface AnalyticsWeek {
  week_start: string;
  published: number;
  measured: number;
  engagement: number;
}

export interface AnalyticsOverview {
  timezone: string;
  published_posts: number;
  measured_posts: number;
  unmeasured_posts: AnalyticsPostRow[];
  totals: { reactions: number; comments: number; reposts: number; impressions: number };
  avg_engagement: number | null;
  engagement_rate: number | null;
  weeks: AnalyticsWeek[];
  top_posts: AnalyticsPostRow[];
  posts: AnalyticsPostRow[];
  source: string;
}

export interface InsightGroup {
  value: string;
  posts: number;
  avg_engagement: number;
  vs_average: number;
}

export interface AnalyticsInsights {
  basis: "not_enough" | "your_data";
  measured_posts: number;
  needed: number;
  note: string;
  avg_engagement?: number;
  dimensions: { key: string; label: string; groups: InsightGroup[] }[];
  findings: { dimension: string; text: string; posts: number; lift: number }[];
}

export type ExperimentVerdict = "missing" | "waiting" | "winner" | "leaning" | "too_close";

export interface PosterExperiment {
  id: string;
  name: string;
  created_at: number;
  variants: { a: AnalyticsPostRow | null; b: AnalyticsPostRow | null };
  verdict: ExperimentVerdict;
  winner: "a" | "b" | null;
  confidence: string | null;
  note: string;
}
