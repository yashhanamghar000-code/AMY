import { createContext, useContext, useEffect, useMemo, useReducer, useRef, type ReactNode } from "react";

import { useCommandCenter } from "../../contexts/CommandCenterContext";
import { listTasks } from "../../services/api/tasks";
import { WORKER_IDS, type WorkerId } from "./team";
import {
  agentLiveReducer,
  createAgentLiveState,
  deriveView,
  isActive,
  type AgentLiveState,
  type AgentView,
} from "./agentModel";

interface AgentLiveValue {
  state: AgentLiveState;
  view: AgentView;
  dismissError: () => void;
  clearWorker: (id: WorkerId) => void;
  refresh: () => void;
}

const AgentLiveContext = createContext<AgentLiveValue | null>(null);

const TERMINAL_EVENTS = new Set(["task.completed", "task.failed", "task.cancelled", "task.created"]);
const COMPLETION_MS = 4000;
const OFFLINE_POLL_MS = 4000;
const WORKER_DONE_MS = 3500;

/**
 * Live state of the one AMY agent for the whole app: task list from
 * GET /tasks plus events from the shared workspace socket. Falls back to
 * polling the task list while the socket is down and a task is active.
 */
export function AgentLiveProvider({ children, enabled = true }: { children: ReactNode; enabled?: boolean }) {
  const { subscribeEvents, liveConnected } = useCommandCenter();
  const [state, dispatch] = useReducer(agentLiveReducer, undefined, createAgentLiveState);
  const loading = useRef(false);

  const refresh = useMemo(
    () => () => {
      if (loading.current) return;
      loading.current = true;
      listTasks()
        .then((tasks) => dispatch({ type: "tasks/loaded", tasks }))
        .catch(() => undefined)
        .finally(() => {
          loading.current = false;
        });
    },
    []
  );

  useEffect(() => {
    if (enabled) refresh();
  }, [refresh, enabled]);

  useEffect(() => dispatch({ type: "connection", connected: liveConnected }), [liveConnected]);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const unsubscribe = subscribeEvents((event) => {
      dispatch({ type: "event", event, at: Date.now() / 1000 });
      if (TERMINAL_EVENTS.has(event.type)) {
        clearTimeout(timer);
        timer = setTimeout(refresh, 500); // pick up final result / timestamps
      }
    });
    return () => {
      clearTimeout(timer);
      unsubscribe();
    };
  }, [subscribeEvents, refresh]);

  // Socket down while something runs: poll the task list instead.
  const hasActive = state.order.some((id) => isActive(state.tasks[id]));
  useEffect(() => {
    if (liveConnected || !hasActive) return;
    const timer = setInterval(refresh, OFFLINE_POLL_MS);
    return () => clearInterval(timer);
  }, [liveConnected, hasActive, refresh]);

  // A completion is shown for a moment, then AMY returns to idle.
  useEffect(() => {
    if (!state.celebrating) return;
    const id = state.celebrating;
    const timer = setTimeout(() => dispatch({ type: "completed/settle", taskId: id }), COMPLETION_MS);
    return () => clearTimeout(timer);
  }, [state.celebrating]);

  // A worker that finished shows it for a moment, then goes back to idle.
  const finishedKey = WORKER_IDS.filter((id) => state.team[id].mode === "completed")
    .map((id) => `${id}@${state.team[id].since}`)
    .join(",");
  useEffect(() => {
    if (!finishedKey) return;
    const timers = finishedKey.split(",").map((entry) => {
      const [id, since] = entry.split("@");
      return setTimeout(() => dispatch({ type: "worker/settle", id: id as WorkerId, since: Number(since) }), WORKER_DONE_MS);
    });
    return () => timers.forEach(clearTimeout);
  }, [finishedKey]);

  const view = useMemo(() => deriveView(state), [state]);
  const value = useMemo<AgentLiveValue>(
    () => ({ state, view, dismissError: () => dispatch({ type: "error/dismiss" }),
      clearWorker: (id: WorkerId) => dispatch({ type: "worker/clear", id }),
      refresh,
    }),
    [state, view, refresh]
  );

  return <AgentLiveContext.Provider value={value}>{children}</AgentLiveContext.Provider>;
}

export function useAgentLive(): AgentLiveValue {
  const value = useContext(AgentLiveContext);
  if (!value) throw new Error("useAgentLive must be used inside <AgentLiveProvider>.");
  return value;
}
