import type { AnalyticsInsights, AnalyticsOverview, PosterExperiment } from "../../types/analytics";
import { apiRequest } from "./client";

const tz = (timezone: string) => `?timezone=${encodeURIComponent(timezone)}`;

/** Dashboard from results typed in for published posts (no LinkedIn analytics API). */
export const getAnalyticsOverview = (timezone: string) => apiRequest<AnalyticsOverview>(`/analytics/overview${tz(timezone)}`);

export const getAnalyticsInsights = (timezone: string) => apiRequest<AnalyticsInsights>(`/analytics/insights${tz(timezone)}`);

export const listExperiments = () => apiRequest<PosterExperiment[]>("/analytics/experiments");

/** Without postB the backend makes a copy of post A (same text, no picture) for the B poster. */
export const createExperiment = (input: { name?: string; post_a: string; post_b?: string }) =>
  apiRequest<PosterExperiment>("/analytics/experiments", { method: "POST", body: input });

export const deleteExperiment = (experimentId: string) =>
  apiRequest<{ deleted: boolean }>(`/analytics/experiments/${encodeURIComponent(experimentId)}`, { method: "DELETE" });
