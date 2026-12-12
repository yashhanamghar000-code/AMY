import { env } from "../../config/env";
import type {
  AssetDetails,
  CampaignInput,
  CreativeOptions,
  FiguresResult,
  ModelStatus,
  PosterAsset,
  PosterFormat,
  PosterSettings,
  TemplateFields,
} from "../../types/creative";
import { apiRequest, getApiWorkspace } from "./client";

export const getCreativeOptions = () => apiRequest<CreativeOptions>("/creative/options");

export const getAsset = (assetId: string) => apiRequest<AssetDetails>(`/assets/${encodeURIComponent(assetId)}`);

export const listCreativeAssets = () => apiRequest<PosterAsset[]>("/creative");

/** Research -> post -> poster as one task (progress arrives over the WebSocket). */
export const startCampaign = (input: CampaignInput) =>
  apiRequest<{ task_id: string }>("/creative/campaigns", { method: "POST", body: input });

/** New background image + poster for an existing post. */
export const generatePoster = (postId: string, settings: PosterSettings & { image_brief?: string } = {}) =>
  apiRequest<{ task_id: string }>("/creative/generate", {
    method: "POST",
    body: { post_id: postId, ...settings },
  });

/** Change text / layout / ratio of a poster without generating a new image (fast, CPU only). */
export const renderPoster = (
  assetId: string,
  changes: TemplateFields & { headline?: string; subtitle?: string; cta?: string; layout?: string; ratio?: string }
) =>
  apiRequest<PosterAsset>(`/creative/posters/${encodeURIComponent(assetId)}/render`, {
    method: "POST",
    body: changes,
  });

/** Poster on brand colours or an uploaded photo, made right away (no image model). */
export const composePoster = (postId: string, settings: PosterSettings) =>
  apiRequest<PosterAsset>("/creative/posters", { method: "POST", body: { post_id: postId, ...settings } });

/** "Change the picture" with words (image-to-image). Texts stay; runs as a task. */
export const editPosterPicture = (assetId: string, instruction: string, strength: number) =>
  apiRequest<{ task_id: string }>(`/creative/posters/${encodeURIComponent(assetId)}/edit`, {
    method: "POST",
    body: { instruction, strength },
  });

/** Upload a photo to use as a poster background. */
export function uploadPhoto(file: File, postId?: string) {
  const form = new FormData();
  form.append("file", file);
  const query = postId ? `?post_id=${encodeURIComponent(postId)}` : "";
  return apiRequest<AssetDetails>(`/creative/photos${query}`, { method: "POST", body: form, timeoutMs: 60_000 });
}

/** Numbers found word for word in the research behind a post. */
export const getResearchFigures = (postId?: string) =>
  apiRequest<FiguresResult>(`/creative/figures${postId ? `?post_id=${encodeURIComponent(postId)}` : ""}`);

/** Preview picture of a template in this workspace's brand colours. */
export function templatePreviewUrl(templateId: string): string {
  const workspace = getApiWorkspace();
  const query = workspace ? `?workspace=${encodeURIComponent(workspace)}` : "";
  return `${env.apiBaseUrl}/creative/templates/${encodeURIComponent(templateId)}/preview${query}`;
}

/** URL of an asset file (works in <img src> and download links: the session cookie authenticates it). */
export function assetUrl(assetId: string, format?: PosterFormat | "pdf", download = false, page?: number): string {
  const params = new URLSearchParams();
  const workspace = getApiWorkspace();
  if (workspace) params.set("workspace", workspace);
  if (format) params.set("format", format);
  if (page) params.set("page", String(page));
  if (download) params.set("download", "true");
  const query = params.toString();
  return `${env.apiBaseUrl}/assets/${encodeURIComponent(assetId)}/file${query ? `?${query}` : ""}`;
}

export const getModelStatus = () => apiRequest<ModelStatus>("/models/status", { timeoutMs: 20_000 });

export const releaseModels = () =>
  apiRequest<ModelStatus>("/models/release", { method: "POST", timeoutMs: 30_000 });
