/**
 * Command-center state as a pure reducer (easy to unit test, no library).
 */

import { AGENTS, INTENT_PIPELINES } from "../constants/agents";
import type { AgentId } from "../types/agents";
import type { Activity, ChatMessage, SystemState } from "../types/chat";
import { getTime } from "../utils/time";

export interface CommandCenterState {
  activeAgent: AgentId | null;
  /** Backend intent of the running task (e.g. CAMPAIGN). */
  activeIntent: string | null;
  systemState: SystemState;
  activeTaskId: string | null;
  listening: boolean;
  liveConnected: boolean;
  activities: Activity[];
  messages: ChatMessage[];
}

export type CommandCenterAction =
  | { type: "command/sent"; text: string; guessedAgent: AgentId; agentName: string }
  | { type: "command/accepted"; taskId: string; agent: AgentId | null; agentName: string; intent: string }
  | { type: "command/failed"; message: string }
  | { type: "task/step"; taskId: string; agent: string }
  | {
      type: "task/finished";
      taskId: string;
      status: string;
      detail?: string;
      poster?: { assetId: string; postId: string } | null;
    }
  | { type: "voice/listening"; listening: boolean }
  | { type: "voice/error"; message: string }
  | { type: "live/status"; connected: boolean }
  | { type: "activity/add"; agent: string; text: string };

const STEP_TEXT: Partial<Record<AgentId, string>> = {
  research: "Research agent is searching the web and reading sources…",
  content: "Content agent is writing the post in your brand voice…",
  creative: "Creative agent is designing the poster…",
};

function agentLabel(id: AgentId): string {
  return AGENTS.find((a) => a.id === id)?.name ?? id;
}

let nextId = 1;
function activity(agent: string, text: string): Activity {
  nextId += 1;
  return { id: Date.now() * 1000 + (nextId % 1000), agent, text, time: getTime() };
}

export function createInitialState(): CommandCenterState {
  return {
    activeAgent: null,
    activeIntent: null,
    systemState: "READY",
    activeTaskId: null,
    listening: false,
    liveConnected: false,
    activities: [
      activity("AMY", "System initialized and ready."),
      activity("SYSTEM", "All agents waiting for instructions."),
    ],
    messages: [
      {
        sender: "amy",
        text: "Hello. I'm AMY. Tell me what you want to accomplish and I'll activate the required agent.",
      },
    ],
  };
}

export function commandCenterReducer(
  state: CommandCenterState,
  action: CommandCenterAction
): CommandCenterState {
  switch (action.type) {
    case "command/sent":
      return {
        ...state,
        activeAgent: action.guessedAgent,
        systemState: "WORKING",
        messages: [
          ...state.messages,
          { sender: "user", text: action.text },
          { sender: "amy", text: `${action.agentName} is being activated...` },
        ],
        activities: [activity("AMY", `Sending command: ${action.text}`), ...state.activities],
      };

    case "command/accepted": {
      const pipeline = INTENT_PIPELINES[action.intent as keyof typeof INTENT_PIPELINES];
      const text = pipeline
        ? `Starting a ${pipeline.label}: ${pipeline.agents.map(agentLabel).join(" → ")}. I'll tell you as each step starts.`
        : action.agent
          ? `${action.agentName} Agent activated. Task ${action.taskId} is now running.`
          : `I understood the request (task ${action.taskId}), but no specialist agent handles it yet.`;

      return {
        ...state,
        activeAgent: action.agent ?? pipeline?.agents[0] ?? null,
        activeIntent: action.intent,
        activeTaskId: action.taskId,
        systemState: "WORKING",
        messages: [...state.messages, { sender: "amy", text }],
        activities: [
          activity(action.agentName, `Backend accepted task ${action.taskId} (${action.intent}).`),
          ...state.activities,
        ],
      };
    }

    case "command/failed":
      return {
        ...state,
        activeAgent: null,
        activeIntent: null,
        activeTaskId: null,
        systemState: "ERROR",
        messages: [...state.messages, { sender: "amy", text: action.message }],
        activities: [activity("AMY", "Command failed."), ...state.activities],
      };

    case "task/step": {
      const id = AGENTS.find((a) => a.id === action.agent)?.id;
      if (action.taskId !== state.activeTaskId || !id || id === state.activeAgent) {
        return state;
      }
      if (state.activeIntent === "CONTENT_PLAN") {
        // A plan alternates writer and designer for every post: show who works, no chat line each time.
        return { ...state, activeAgent: id };
      }
      const text = STEP_TEXT[id] ?? `${agentLabel(id)} agent is working…`;
      return {
        ...state,
        activeAgent: id,
        messages: [...state.messages, { sender: "amy", text }],
      };
    }

    case "task/finished": {
      if (action.taskId !== state.activeTaskId) {
        return state;
      }
      const ok = action.status === "COMPLETED";
      const campaign = state.activeIntent === "CAMPAIGN";
      const plan = state.activeIntent === "CONTENT_PLAN";
      const poster = ok && action.poster ? action.poster : undefined;
      const intel = state.activeIntent === "TREND_SCAN" || state.activeIntent === "COMPETITOR_WATCH";
      const text = ok && intel
        ? state.activeIntent === "TREND_SCAN"
          ? "The trend radar is ready: news items and post ideas are on the Research page."
          : "The competitor watch report is ready on the Research page."
        : ok && plan
        ? "Your content plan is ready. The posts wait for approval in Calendar; nothing is published until you approve and schedule them."
        : ok
        ? campaign
          ? poster
            ? "Your campaign is ready: research, a post draft and a poster. Review them before anything is published."
            : "Your campaign finished. The post draft is waiting for review in Posts."
          : `Task ${action.taskId} completed.`
        : `Task ${action.taskId} ended with status ${action.status}${action.detail ? `: ${action.detail}` : "."}`;

      return {
        ...state,
        activeAgent: null,
        activeIntent: null,
        activeTaskId: null,
        systemState: ok ? "COMPLETED" : "ERROR",
        messages: [...state.messages, poster ? { sender: "amy", text, poster } : { sender: "amy", text }],
        activities: [activity("AMY", text), ...state.activities],
      };
    }

    case "voice/listening":
      return {
        ...state,
        listening: action.listening,
        activities: action.listening
          ? [activity("AMY", "Listening for your command..."), ...state.activities]
          : state.activities,
      };

    case "voice/error":
      return {
        ...state,
        listening: false,
        messages: [...state.messages, { sender: "amy", text: action.message }],
      };

    case "live/status":
      return { ...state, liveConnected: action.connected };

    case "activity/add":
      return { ...state, activities: [activity(action.agent, action.text), ...state.activities] };

    default:
      return state;
  }
}
