import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useAuth } from "../../contexts/AuthContext";
import { MODE_LABEL, isActive, skillLabel, type FeedItem } from "./agentModel";
import { useAgentLive } from "./AgentLiveContext";
import { ActivityFeed } from "./components/ActivityFeed";
import { AgentPanel } from "./components/AgentPanel";
import { CommandConsole } from "./components/CommandConsole";
import { InspectPanel, type Selection } from "./components/InspectPanel";
import { PlaygroundControls } from "./components/PlaygroundControls";
import { PlaygroundEngine, type SceneState, type Target } from "./engine/scene";

/**
 * Pixel Playground: AMY's virtual office. One pixel character — the
 * existing AMY agent — whose every state comes from real task events.
 */
export function PlaygroundPage() {
  const { workspace } = useAuth();
  const { state, view } = useAgentLive();
  const canvas = useRef<HTMLCanvasElement>(null);
  const engine = useRef<PlaygroundEngine | null>(null);
  const [selection, setSelection] = useState<Selection | null>(null);
  const [hover, setHover] = useState<Target | null>(null);

  const select = useCallback((s: Selection | null) => setSelection(s), []);

  useEffect(() => {
    if (!canvas.current) return;
    const e = new PlaygroundEngine(canvas.current, {
      onSelect: (target) => setSelection({ type: target }),
      onHover: setHover,
    });
    engine.current = e;
    return () => {
      e.destroy();
      engine.current = null;
    };
  }, []);

  const board = useMemo(() => {
    const tasks = state.order.map((id) => state.tasks[id]);
    return {
      pending: tasks.filter((t) => t.status === "QUEUED" || t.status === "CREATED").length,
      active: tasks.filter((t) => isActive(t) && t.status !== "QUEUED" && t.status !== "CREATED").length,
      done: tasks.filter((t) => t.status === "COMPLETED").length,
      failed: tasks.filter((t) => t.status === "FAILED").length,
    };
  }, [state.order, state.tasks]);

  const scene = useMemo<SceneState>(
    () => ({
      mode: view.mode,
      connected: state.connected,
      workspaceName: workspace?.name ?? "",
      activity: view.activity,
      skill: view.current?.skill ?? null,
      progress: view.current?.progress ?? null,
      board,
      receivedSignal: state.receivedSignal,
      postSignal: state.postSignal,
    }),
    [view, state.connected, state.receivedSignal, state.postSignal, workspace?.name, board]
  );

  useEffect(() => {
    engine.current?.setState(scene);
  }, [scene]);

  // Overlay labels follow world anchors; the engine moves them every frame.
  const agentLabel = useRef<HTMLDivElement>(null);
  const stationLabel = useRef<HTMLDivElement>(null);
  const boardLabel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    engine.current?.setLabel("agent", agentLabel.current);
    engine.current?.setLabel("workstation", stationLabel.current);
    engine.current?.setLabel("board", boardLabel.current);
  }, []);

  const task = view.current;

  return (
    <div className="pg">
      <canvas ref={canvas} className="pg-canvas" aria-hidden="true" />
      <p className="sr-only" aria-live="polite">
        AMY status: {MODE_LABEL[view.mode]} — {view.activity}
      </p>

      <div className="pg-labels" aria-hidden="true">
        <div ref={agentLabel} className={`tag-agent mode-${view.mode}`} data-agent-character="amy">
          {(view.mode !== "idle" || hover === "agent") && (
            <div className="tag-bubble">
              {view.mode === "working" && task?.skill ? `${skillLabel(task.skill)} · ` : ""}
              {view.activity}
              {task?.progress !== null && task?.progress !== undefined && view.mode === "working" ? ` · ${task.progress}%` : ""}
            </div>
          )}
          <div className="tag-name">
            <i /> AMY
          </div>
        </div>
        <div ref={stationLabel} className={`tag-object ${hover === "workstation" ? "show" : ""}`}>
          Workstation
        </div>
        <div ref={boardLabel} className={`tag-object ${hover === "board" ? "show" : ""}`}>
          Task board
        </div>
      </div>

      {!state.connected && (
        <div className="pg-offline" role="status">
          Live connection lost — reconnecting. Showing the last known state.
        </div>
      )}

      <AgentPanel onOpen={() => select({ type: "agent" })} />
      <ActivityFeed onSelect={(item: FeedItem) => select({ type: "event", item })} />
      <CommandConsole />
      <PlaygroundControls
        onZoomIn={() => engine.current?.zoomBy(1.2)}
        onZoomOut={() => engine.current?.zoomBy(1 / 1.2)}
        onReset={() => {
          engine.current?.resetCamera();
          setSelection(null);
        }}
        onFind={() => engine.current?.focusAgent()}
        onSelect={(target) => select({ type: target })}
      />
      {selection && <InspectPanel selection={selection} onSelect={select} onClose={() => select(null)} />}
    </div>
  );
}

export default PlaygroundPage;
