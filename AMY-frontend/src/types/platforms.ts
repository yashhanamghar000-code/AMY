export type Network = "instagram" | "x" | "facebook";

/** One network's version of a post (GET /content/{id}/adaptations). */
export interface NetworkVersion {
  platform: Network;
  label: string;
  text: string;
  /** X threads have several parts; other networks one. */
  parts: string[];
  length: number;
  limit: number;
  ratio: string;
  notes: string[];
}

export interface PostAdaptations {
  post_id: string;
  has_poster: boolean;
  versions: NetworkVersion[];
  note: string;
}
