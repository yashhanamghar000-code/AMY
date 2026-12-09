export type AgentId =
  | "research"
  | "competitor"
  | "keyword"
  | "content"
  | "creative"
  | "linkedin";

/** How an agent is presented in the UI. */
export interface AgentView {
  id: AgentId;
  name: string;
  role: string;
  icon: string;
  position: string;
}
