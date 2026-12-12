import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useAuth } from "../../contexts/AuthContext";
import { INTENT_TO_AGENT } from "../../constants/agents";
import type { Intent } from "../../types/tasks";
import { MODE_LABEL, isActive, type FeedItem } from "./agentModel";
import { useAgentLive } from "./AgentLiveContext";
import { StandupCard } from "./components/StandupCard";
import { ActivityFeed } from "./components/ActivityFeed";
import { AgentPanel } from "./components/AgentPanel";
import { CommandConsole } from "./components/CommandConsole";
import { InspectPanel, type Selection } from "./components/InspectPanel";
import { PlaygroundControls } from "./components/PlaygroundControls";
import { PlaygroundEngine, type SceneState, type Target } from "./engine/scene";
import { WORKERS, WORKER_IDS, WORKER_MODE_LABEL, isWorkerId, workerActivity, type WorkerId, type WorkerMode } from "./team";

/**
 * Pixel Playground: AMY's virtual office. AMY (the lead) and one pixel
 * person per real specialist agent module; every state comes from real
 * task events or the task list — nothing is simulated.
 */
export function PlaygroundPage() {
  const { workspace } = useAuth();
  const { state, view } = useAgentLive();
  const canvas = useRef<HTMLCanvasElement>(null);
  const engine = useRef<PlaygroundEngine | null>(null);
  const [selection, setSelection] = useState<Selection | null>(null);
  const [hover, setHover] = useState<Target | null>(null);

  const labels = useRef(new Map<string, HTMLDivElement>());
  const select = useCallback((s: Selection | null) => setSelection(s), []);

  useEffect(() => {
    if (!canvas.current) return;
    const e = new PlaygroundEngine(canvas.current, {
      onSelect: (target) => setSelection({ type: target }),
      onHover: setHover,
    });
    engine.current = e;
    labels.current.forEach((el, key) => e.setLabel(key, el));
    return () => {
      e.destroy();
      engine.current = null;
    };
  }, []);

  const tasks = useMemo(() => state.order.map((id) => state.tasks[id]), [state.order, state.tasks]);

  const board = useMemo(
    () => ({
      pending: tasks.filter((t) => t.status === "QUEUED" || t.status === "CREATED").length,
      active: tasks.filter((t) => isActive(t) && t.status !== "QUEUED" && t.status !== "CREATED").length,
      done: tasks.filter((t) => t.status === "COMPLETED").length,
      failed: tasks.filter((t) => t.status === "FAILED").length,
    }),
    [tasks]
  );

  // Worker modes: their own events, plus a task the page only knows from
  // GET /tasks (opened mid-run) shown on the agent its intent maps to.
  const modes = useMemo(() => {
    const out = Object.fromEntries(WORKER_IDS.map((id) => [id, state.team[id].mode])) as Record<WorkerId, WorkerMode>;
    for (const t of tasks) {
      if (t.status !== "RUNNING" || t.live) continue;
      const id = t.intent ? INTENT_TO_AGENT[t.intent as Intent] : undefined;
      if (id && isWorkerId(id) && out[id] === "idle") out[id] = "working";
    }
    return out;
  }, [state.team, tasks]);

  const visit = useMemo<WorkerId | null>(() => {
    const t = view.current;
    if (view.mode !== "working" || !t) return null;
    if (t.skillActive && isWorkerId(t.skill)) return t.skill;
    const byIntent = t.intent ? INTENT_TO_AGENT[t.intent as Intent] : undefined;
    return !t.live && byIntent && isWorkerId(byIntent) ? byIntent : null;
  }, [view]);

  const published = useMemo(() => state.feed.filter((f) => f.event.type === "post.published").length, [state.feed]);

  const scene = useMemo<SceneState>(
    () => ({
      mode: view.mode,
      connected: state.connected,
      workspaceName: workspace?.name ?? "",
      activity: view.activity,
      progress: view.current?.progress ?? null,
      visit,
      team: Object.fromEntries(
        WORKER_IDS.map((id) => [id, { mode: modes[id], progress: state.team[id].progress }])
      ) as SceneState["team"],
      board,
      receivedSignal: state.receivedSignal,
      postSignal: state.postSignal,
      published,
    }),
    [view, state.connected, state.receivedSignal, state.postSignal, state.team, workspace?.name, board, modes, visit, published]
  );

  useEffect(() => {
    engine.current?.setState(scene);
  }, [scene]);

  // Overlay labels follow world anchors; the engine moves them every frame.
  const labelRef = useCallback(
    (key: string) => (el: HTMLDivElement | null) => {
      if (el) labels.current.set(key, el);
      else labels.current.delete(key);
      engine.current?.setLabel(key, el);
    },
    []
  );
  const refs = useMemo(() => {
    const map: Record<string, (el: HTMLDivElement | null) => void> = { agent: labelRef("agent"), board: labelRef("board") };
    for (const id of WORKER_IDS) map[`worker:${id}`] = labelRef(`worker:${id}`);
    return map;
  }, [labelRef]);

  // Fit the office into the space the floating panels leave free.
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = root.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const measure = () => {
      const box = el.getBoundingClientRect();
      const side = el.querySelector(".pg-side")?.getBoundingClientRect();
      const consoleBox = el.querySelector(".pg-console")?.getBoundingClientRect();
      const wide = box.width > 900;
      const bottom = consoleBox ? box.bottom - consoleBox.top + 8 : 0;
      engine.current?.setInsets({
        left: wide && side ? side.right - box.left + 8 : 4,
        top: wide ? 8 : side ? side.bottom - box.top + 6 : 8,
        right: 8,
        bottom,
      });
    };
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    el.querySelectorAll(".pg-side, .pg-console").forEach((n) => ro.observe(n));
    measure();
    return () => ro.disconnect();
  }, []);

  const task = view.current;

  return (
    <div className="pg" ref={root}>
      <canvas ref={canvas} className="pg-canvas" aria-hidden="true" />
      <p className="sr-only" aria-live="polite">
        AMY status: {MODE_LABEL[view.mode]} — {view.activity}
      </p>
      <ul className="sr-only" aria-label="Team status">
        {WORKERS.map((w) => (
          <li key={w.id} data-worker-status={w.id}>
            {w.name}: {WORKER_MODE_LABEL[modes[w.id]]}
          </li>
        ))}
      </ul>

      <div className="pg-labels" aria-hidden="true">
        <div ref={refs.agent} className={`tag-agent lead mode-${view.mode}`} data-agent-character="amy">
          {(view.mode !== "idle" || hover === "agent") && (
            <div className={`tag-bubble speech mode-${view.mode}`} key={view.activity}>
              {view.mode === "error" ? "Task failed — click for details" : view.activity}
            </div>
          )}
          <div className="tag-name">
            <i /> amy·lead
          </div>
        </div>
        {WORKERS.map((w) => {
          const mode = modes[w.id];
          const key = `worker:${w.id}` as const;
          // Speech bubble: live steps, the completion line (until the worker settles) and errors.
          const showBubble = mode !== "idle" || hover === key;
          return (
            <div key={w.id} ref={refs[key]} className={`tag-agent mode-${mode}`} data-agent-character={w.id}>
              {showBubble && (
                <div className={`tag-bubble speech mode-${mode}`} key={state.team[w.id].message ?? mode}>
                  {hover === key && mode === "idle" ? w.role : workerActivity(w, { ...state.team[w.id], mode })}
                </div>
              )}
              <div className="tag-name">
                <i /> {w.tag}
              </div>
            </div>
          );
        })}
        <div ref={refs.board} className={`tag-object ${hover === "board" ? "show" : ""}`}>
          Task board
        </div>
      </div>

      {!state.connected && (
        <div className="pg-offline" role="status">
          Live connection lost — reconnecting. Showing the last known state.
        </div>
      )}

      <div className="pg-side">
        <AgentPanel
          modes={modes}
          onOpen={() => select({ type: "agent" })}
          onWorker={(id) => select({ type: `worker:${id}` })}
        />
        <StandupCard />
        <ActivityFeed onSelect={(item: FeedItem) => select({ type: "event", item })} />
      </div>
      <CommandConsole />
      <PlaygroundControls
        onZoomIn={() => engine.current?.zoomBy(1.2)}
        onZoomOut={() => engine.current?.zoomBy(1 / 1.2)}
        onReset={() => {
          engine.current?.resetCamera();
          setSelection(null);
        }}
        onFind={() => engine.current?.focusAgent("amy")}
        onSelect={(target) => select({ type: target })}
      />
      {selection && <InspectPanel selection={selection} onSelect={select} onClose={() => select(null)} />}
    </div>
  );
}

export default PlaygroundPage;
