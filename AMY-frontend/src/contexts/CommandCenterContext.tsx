import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { AGENTS, INTENT_TO_AGENT } from "../constants/agents";
import { useVoiceInput } from "../hooks/useVoiceInput";
import { useTaskTracker } from "../hooks/useTaskTracker";
import { sendCommand } from "../services/api/amy";
import { getApiWorkspace } from "../services/api/client";
import { ApiError } from "../services/api/errors";
import { connectEventSocket, workspaceSocketUrl } from "../services/integrations/eventSocket";
import {
  commandCenterReducer,
  createInitialState,
  type CommandCenterState,
} from "../store/commandCenterStore";
import type { AgentView } from "../types/agents";
import type { Task, TaskEvent } from "../types/tasks";
import { detectAgent } from "../utils/detectAgent";
import { readCampaignResult } from "../features/create/campaignResult";

export type TaskEventListener = (event: TaskEvent) => void;

interface CommandCenterValue extends CommandCenterState {
  activeAgentInfo: AgentView | undefined;
  runCommand: (text: string) => Promise<void>;
  startVoice: () => void;
  /** Every live event from the workspace socket (one shared connection). */
  subscribeEvents: (listener: TaskEventListener) => () => void;
}

const CommandCenterContext = createContext<CommandCenterValue | null>(null);

function agentName(id: string | null | undefined): string {
  return AGENTS.find((agent) => agent.id === id)?.name ?? "AMY";
}

export function CommandCenterProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(commandCenterReducer, undefined, createInitialState);
  const [refreshKey, setRefreshKey] = useState(0);
  const listeners = useRef(new Set<TaskEventListener>());
  const subscribeEvents = useCallback((listener: TaskEventListener) => {
    listeners.current.add(listener);
    return () => {
      listeners.current.delete(listener);
    };
  }, []);

  // Live events: refresh the tracked task as soon as anything happens.
  const workspaceId = getApiWorkspace();

  useEffect(
    () =>
      connectEventSocket({
        url: workspaceSocketUrl(workspaceId),
        onEvent: (event) => {
          listeners.current.forEach((listener) => listener(event));
          if (event.type === "agent.started" && event.task_id && event.agent) {
            dispatch({ type: "task/step", taskId: event.task_id, agent: event.agent });
          }
          if (event.task_id) {
            setRefreshKey((key) => key + 1);
          }
        },
        onStatusChange: (connected) => dispatch({ type: "live/status", connected }),
      }),
    [workspaceId]
  );

  const onFinished = useCallback((task: Task) => {
    const { poster } = readCampaignResult(task);
    dispatch({
      type: "task/finished",
      taskId: task.id,
      status: task.status,
      detail: task.error ?? undefined,
      poster: poster ? { assetId: poster.asset_id, postId: poster.post_id } : null,
    });
  }, []);

  useTaskTracker(state.activeTaskId, onFinished, refreshKey);

  const runCommand = useCallback(async (raw: string) => {
    const text = raw.trim();
    if (!text) {
      return;
    }

    const guessed = detectAgent(text);
    dispatch({ type: "command/sent", text, guessedAgent: guessed, agentName: agentName(guessed) });

    try {
      const accepted = await sendCommand(text);
      const agent = INTENT_TO_AGENT[accepted.intent] ?? null;

      dispatch({
        type: "command/accepted",
        taskId: accepted.task_id,
        agent,
        agentName: agentName(agent),
        intent: accepted.intent,
      });
    } catch (error) {
      const reachable = error instanceof ApiError && error.status > 0;
      dispatch({
        type: "command/failed",
        message: reachable
          ? `AMY could not run that command: ${(error as ApiError).message}`
          : "I couldn't reach the AMY backend. Please make sure the API server is running.",
      });
    }
  }, []);

  const voiceHandlers = useMemo(
    () => ({
      onStart: () => dispatch({ type: "voice/listening", listening: true }),
      onEnd: () => dispatch({ type: "voice/listening", listening: false }),
      onError: () =>
        dispatch({ type: "voice/error", message: "I couldn't understand the voice input. Please try again." }),
      onUnsupported: () =>
        dispatch({ type: "voice/error", message: "Speech recognition is not supported in this browser." }),
      onResult: (spoken: string) => {
        void runCommand(spoken);
      },
    }),
    [runCommand]
  );

  const voice = useVoiceInput(voiceHandlers);
  const startVoice = useCallback(() => void voice(), [voice]);

  const value = useMemo<CommandCenterValue>(
    () => ({
      ...state,
      activeAgentInfo: AGENTS.find((agent) => agent.id === state.activeAgent),
      runCommand,
      startVoice,
      subscribeEvents,
    }),
    [state, runCommand, startVoice, subscribeEvents]
  );

  return <CommandCenterContext.Provider value={value}>{children}</CommandCenterContext.Provider>;
}

export function useCommandCenter(): CommandCenterValue {
  const value = useContext(CommandCenterContext);
  if (!value) {
    throw new Error("useCommandCenter must be used inside <CommandCenterProvider>.");
  }
  return value;
}
