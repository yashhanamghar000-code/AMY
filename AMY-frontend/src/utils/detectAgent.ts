import { AGENTS, AGENT_KEYWORDS } from "../constants/agents";
import type { AgentId } from "../types/agents";

/**
 * Instant client-side guess of which agent a command targets, used only
 * for visual feedback until the backend returns the real intent.
 */
export function detectAgent(command: string): AgentId {
  const normalized = command.toLowerCase();

  for (const agent of AGENTS) {
    if (AGENT_KEYWORDS[agent.id].some((keyword) => normalized.includes(keyword))) {
      return agent.id;
    }
  }

  return "content";
}
