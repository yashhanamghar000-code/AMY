/** Posters, campaigns and AI model status (see backend /creative and /models). */

export type PosterFormat = "png" | "jpg" | "svg";

export interface Choice {
  id: string;
  label: string;
}

export interface RatioChoice extends Choice {
  size: [number, number];
}

export interface CreativeOptions {
  ratios: RatioChoice[];
  layouts: Choice[];
  styles: Choice[];
}

/** Editable poster settings sent with a campaign or a new image. */
export interface PosterSettings {
  aspect_ratio?: string;
  layout?: string;
  style?: string;
  headline?: string;
  subtitle?: string;
  cta?: string;
  seed?: number;
}

export interface CampaignInput extends PosterSettings {
  topic: string;
  urls: string[];
  include_company_site: boolean;
}

export interface PosterText {
  headline: string;
  subtitle: string;
  cta: string;
  layout: string;
  ratio: string;
  style?: string;
}

/** A stored poster asset (GET /creative, POST /creative/posters/{id}/render). */
export interface PosterAsset {
  id: string;
  asset_type: string;
  width?: number;
  height?: number;
  formats?: Partial<Record<PosterFormat, string>>;
  background_asset_id?: string;
  post_id?: string;
  poster?: PosterText;
  created_at?: number;
}

/** GET /assets/{id}: what the editor needs (no storage paths). */
export interface AssetDetails extends Omit<PosterAsset, "formats"> {
  formats: PosterFormat[];
}

/** Result of the creative agent inside a task. */
export interface CreativeResult {
  asset_id: string;
  post_id: string;
  aspect_ratio?: string;
  layout?: string;
  headline?: string;
  subtitle?: string;
  cta?: string;
  formats?: Partial<Record<PosterFormat, string>>;
}

export interface ResearchSource {
  title: string;
  url: string;
  domain: string;
  published_at?: string | null;
  source_type?: string;
  summary?: string;
}

export interface ResearchSummary {
  topic: string;
  summary: string;
  trends?: string[];
  important_findings?: string[];
  sources?: ResearchSource[];
}

export type ModelState =
  | "mock"
  | "ready"
  | "loaded"
  | "not_installed"
  | "not_running"
  | "hosted"
  | "not_configured";

export interface ModelInfo {
  label: string;
  state: ModelState;
  state_label: string;
  available: boolean;
  hint: string | null;
  /** Admin-only details. */
  model?: string | null;
  loaded?: boolean;
  vram_mb?: number | null;
  workflow?: string;
  vram_total_mb?: number | null;
  vram_free_mb?: number | null;
}

export interface ModelStatus {
  mock_mode: boolean;
  content_model: ModelInfo;
  image_model: ModelInfo;
  generation: {
    busy: boolean;
    running: string | null;
    queued: number;
    sequential_loading?: boolean;
    last_model_on_gpu?: string | null;
  };
  gpu?: { name: string; total_mb: number; used_mb: number } | null;
}
