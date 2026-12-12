import type { ResearchSource, ResearchSummary } from "./creative";

export interface ResearchListItem {
  id: string;
  topic: string;
  title: string;
  summary: string;
  sources: number;
  high_quality_sources: number;
  saved: boolean;
  posts: number;
  created_at: number | string | null;
}

export interface ResearchDetail {
  id: string;
  topic: string;
  title?: string;
  saved?: boolean;
  result: ResearchSummary & { sources: ResearchSource[] };
  evidence_pages: number;
  created_at: number | string | null;
}

export interface TrendItem extends ResearchSource {
  snippet: string;
  query: string;
}

export interface TrendIdea {
  idea: string;
  angle: string;
  source_url: string;
  source_title: string;
}

export interface TrendScan {
  id: string;
  queries: string[];
  items: TrendItem[];
  ideas: TrendIdea[];
  note: string;
  created_at: number;
}

export interface CompetitorWatch {
  id: string;
  name: string;
  url: string;
  last_checked_at: number | null;
  last_error: string | null;
  items: number;
}

export interface WatchLink {
  title: string;
  url: string;
}

export interface WatchResult {
  watch_id: string;
  name: string;
  url: string;
  first_check: boolean;
  new_items: WatchLink[];
  recent_items: WatchLink[];
  error: string | null;
}

export interface CompetitorReport {
  id: string;
  summary: string;
  watches: WatchResult[];
  created_at: number;
}
