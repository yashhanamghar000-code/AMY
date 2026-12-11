import type { CreativeResult, ResearchSummary } from "../../types/creative";
import type { Task } from "../../types/tasks";

export interface CampaignOutcome {
  research: ResearchSummary | null;
  postId: string | null;
  poster: CreativeResult | null;
}

type AgentResults = Record<string, { post_id?: string; result?: unknown } | undefined>;

/** Pull research, post id and poster out of a finished campaign task. */
export function readCampaignResult(task: Pick<Task, "result">): CampaignOutcome {
  const agents = ((task.result as { agents?: AgentResults } | null | undefined)?.agents ?? {}) as AgentResults;
  const poster = (agents.creative?.result as CreativeResult | undefined) ?? null;
  return {
    research: (agents.research?.result as ResearchSummary | undefined) ?? null,
    postId: agents.content?.post_id ?? poster?.post_id ?? null,
    poster: poster?.asset_id ? poster : null,
  };
}
