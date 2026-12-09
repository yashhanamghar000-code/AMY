/**
 * Command-center state as a pure reducer (easy to unit test, no library).
 */

import type { AgentId } from "../types/agents";
import type { Activity, ChatMessage, SystemState } from "../types/chat";
import { getTime } from "../utils/time";

export interface CommandCenterState {
  activeAgent: AgentId | null;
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
  | { type: "task/finished"; taskId: string; status: string; detail?: string }
  | { type: "voice/listening"; listening: boolean }
  | { type: "voice/error"; message: string }
  | { type: "live/status"; connected: boolean }
  | { type: "activity/add"; agent: string; text: string };

let nextId = 1;
function activity(agent: string, text: string): Activity {
  nextId += 1;
  return { id: Date.now() * 1000 + (nextId % 1000), agent, text, time: getTime() };
}

export function createInitialState(): CommandCenterState {
  return {
    activeAgent: null,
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
      const text = action.agent
        ? `${action.agentName} Agent activated. Task ${action.taskId} is now running.`
        : `I understood the request (task ${action.taskId}), but no specialist agent handles it yet.`;

      return {
        ...state,
        activeAgent: action.agent,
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
        activeTaskId: null,
        systemState: "ERROR",
        messages: [...state.messages, { sender: "amy", text: action.message }],
        activities: [activity("AMY", "Command failed."), ...state.activities],
      };

    case "task/finished": {
      if (action.taskId !== state.activeTaskId) {
        return state;
      }
      const ok = action.status === "COMPLETED";
      const text = ok
        ? `Task ${action.taskId} completed.`
        : `Task ${action.taskId} ended with status ${action.status}${action.detail ? `: ${action.detail}` : "."}`;

      return {
        ...state,
        activeAgent: null,
        activeTaskId: null,
        systemState: ok ? "COMPLETED" : "ERROR",
        messages: [...state.messages, { sender: "amy", text }],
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
