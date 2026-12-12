import type { AgentId, AgentView } from "../types/agents";
import type { Intent } from "../types/tasks";

export const AGENTS: readonly AgentView[] = [
  { id: "research", name: "Research", role: "Trends & intelligence", icon: "⌕", position: "research" },
  { id: "competitor", name: "Competitor", role: "Competitor monitoring", icon: "◈", position: "competitor" },
  { id: "keyword", name: "Keywords", role: "Keywords & hashtags", icon: "#", position: "keyword" },
  { id: "content", name: "Content", role: "Post generation", icon: "✦", position: "content" },
  { id: "creative", name: "Creative", role: "Visual generation", icon: "◉", position: "creative" },
  { id: "linkedin", name: "LinkedIn", role: "Publishing & scheduling", icon: "↗", position: "linkedin" },
];

/** Used only for an instant visual guess before the backend answers. */
export const AGENT_KEYWORDS: Record<AgentId, readonly string[]> = {
  research: ["research", "trend", "trends", "news", "topic", "find"],
  competitor: ["competitor", "competitors", "competition", "competitive"],
  keyword: ["keyword", "keywords", "hashtag", "hashtags", "seo", "search term"],
  content: ["content", "post", "write", "caption", "linkedin post", "create content"],
  creative: ["image", "creative", "design", "visual", "graphic"],
  linkedin: ["linkedin", "publish", "schedule", "post it"],
};

/** Intents that run several agents one after another (no single agent). */
export const INTENT_PIPELINES: Partial<Record<Intent, { label: string; agents: readonly AgentId[] }>> = {
  CAMPAIGN: { label: "campaign", agents: ["research", "content", "creative"] },
  CONTENT_PLAN: { label: "content plan", agents: ["content", "creative"] },
};

/** Backend intent → agent shown in the UI. GENERAL has no agent. */
export const INTENT_TO_AGENT: Partial<Record<Intent, AgentId>> = {
  RESEARCH: "research",
  COMPETITOR_RESEARCH: "competitor",
  KEYWORD_RESEARCH: "keyword",
  CONTENT_GENERATION: "content",
  CREATIVE_GENERATION: "creative",
  LINKEDIN_PUBLISH: "linkedin",
  LINKEDIN_SCHEDULE: "linkedin",
  TREND_SCAN: "research",
  COMPETITOR_WATCH: "competitor",
};

export const QUICK_COMMANDS: readonly { label: string; command: string }[] = [
  { label: "Research trends", command: "Research AI trends on LinkedIn" },
  { label: "Analyze competitors", command: "Find competitor posts" },
  { label: "Create content", command: "Create a LinkedIn post" },
];
