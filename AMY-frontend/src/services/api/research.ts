import type {
  CompetitorReport,
  CompetitorWatch,
  ResearchDetail,
  ResearchListItem,
  TrendScan,
} from "../../types/research";
import { apiRequest } from "./client";

const id = encodeURIComponent;

/** Research library: saved/past research reports, newest first. */
export const listResearch = (filters: { q?: string; saved?: boolean } = {}) => {
  const params = new URLSearchParams();
  if (filters.q?.trim()) params.set("q", filters.q.trim());
  if (filters.saved) params.set("saved", "true");
  const query = params.toString();
  return apiRequest<ResearchListItem[]>(query ? `/research?${query}` : "/research");
};

export const getResearch = (researchId: string) => apiRequest<ResearchDetail>(`/research/${id(researchId)}`);

export const updateResearch = (researchId: string, changes: { saved?: boolean; title?: string }) =>
  apiRequest<{ id: string; saved: boolean; title: string }>(`/research/${id(researchId)}`, {
    method: "PATCH",
    body: changes,
  });

export const deleteResearch = (researchId: string) =>
  apiRequest<{ deleted: boolean }>(`/research/${id(researchId)}`, { method: "DELETE" });

/** Write a post draft that reuses a saved research report. */
export const generatePostFromResearch = (researchId: string) =>
  apiRequest<{ task_id: string }>("/content/generate", { method: "POST", body: { research_id: researchId } });

export const runTrendRadar = () => apiRequest<{ task_id: string }>("/research/trends", { method: "POST" });

export const listTrendScans = () => apiRequest<TrendScan[]>("/research/trends");

export const listWatches = () => apiRequest<CompetitorWatch[]>("/competitors/watch");

export const addWatch = (input: { name: string; url: string }) =>
  apiRequest<CompetitorWatch>("/competitors/watch", { method: "POST", body: input });

export const deleteWatch = (watchId: string) =>
  apiRequest<{ deleted: boolean }>(`/competitors/watch/${id(watchId)}`, { method: "DELETE" });

export const checkWatches = () => apiRequest<{ task_id: string }>("/competitors/watch/check", { method: "POST" });

export const listCompetitorReports = () => apiRequest<CompetitorReport[]>("/competitors/reports");
