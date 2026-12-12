import { env } from "../../config/env";
import type { Network, PostAdaptations } from "../../types/platforms";
import { apiRequest, getApiWorkspace } from "./client";

export const getAdaptations = (postId: string) =>
  apiRequest<PostAdaptations>(`/content/${encodeURIComponent(postId)}/adaptations`);

/** Download link for the post's poster at the network's size (the session cookie authenticates it). */
export function adaptedPosterUrl(postId: string, network: Network): string {
  const workspace = getApiWorkspace();
  const query = workspace ? `?workspace=${encodeURIComponent(workspace)}` : "";
  return `${env.apiBaseUrl}/content/${encodeURIComponent(postId)}/adaptations/${network}/poster${query}`;
}
