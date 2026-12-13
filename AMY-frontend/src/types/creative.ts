/** Posters, campaigns and AI model status (see backend /creative and /models). */

export type PosterFormat = "png" | "jpg" | "svg";

export interface Choice {
  id: string;
  label: string;
}

export interface RatioChoice extends Choice {
  size: [number, number];
}

export interface ChartItem {
  label: string;
  value: number;
}

/** A ready-made poster design (quote, key number, chart, event, hiring, launch). */
export interface PosterTemplate extends Choice {
  description: string;
  layout: string;
  style: string;
  background: PosterBackground;
  badge: string;
  /** Which fields the template uses, with a hint for each. */
  fields: Partial<Record<"headline" | "subtitle" | "cta" | "badge" | "source", string>>;
}

export type PosterBackground = "ai" | "brand" | "photo";
export type ImageQuality = "fast" | "high";

export interface CreativeOptions {
  ratios: RatioChoice[];
  layouts: Choice[];
  styles: Choice[];
  templates?: PosterTemplate[];
  backgrounds?: Choice[];
  qualities?: Choice[];
}

/** Extra poster text used by templates. */
export interface TemplateFields {
  template?: string;
  badge?: string;
  source?: string;
  chart?: ChartItem[];
  chart_unit?: string;
}

/** A number found word for word in a page the research read. */
export interface ResearchFigure {
  value: string;
  number: number;
  unit: string;
  sentence: string;
  url: string;
  domain: string;
  title: string;
}

export interface FiguresResult {
  research_topic: string | null;
  figures: ResearchFigure[];
  note: string;
}

/** Editable poster settings sent with a campaign or a new image. */
export interface PosterSettings extends TemplateFields {
  background?: PosterBackground;
  background_asset_id?: string;
  quality?: ImageQuality;
  aspect_ratio?: string;
  layout?: string;
  style?: string;
  headline?: string;
  subtitle?: string;
  cta?: string;
  seed?: number;
  /** What the AI picture should show; empty = AMY writes it from the post's topic. */
  image_brief?: string;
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
  template?: string | null;
  background?: PosterBackground;
  badge?: string;
  source?: string;
  chart?: ChartItem[];
  chart_unit?: string;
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
  /** What the AI picture was asked to show (the image brief). */
  concept?: string;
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
  /** Source quality score, added by the backend. */
  quality?: SourceQuality | null;
}

export interface SourceQuality {
  score: number;
  label: "high" | "medium" | "low";
  reasons: string[];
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
