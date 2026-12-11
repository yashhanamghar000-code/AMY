import { useState } from "react";

import { Link } from "../../../app/router";
import { useAuth } from "../../../contexts/AuthContext";
import { cancelTask } from "../../../services/api/tasks";
import { MODE_LABEL, agentName, intentLabel } from "../agentModel";
import { useAgentLive } from "../AgentLiveContext";
import { ago } from "../format";
import { FloatingPanel, Progress, Row } from "./FloatingPanel";
import { PixelAvatar } from "./PixelAvatar";
import { WORKERS, WORKER_MODE_LABEL, workerActivity, type WorkerId, type WorkerMode } from "../team";

/** Facts about the one AMY agent, all from the live model. */
export function AgentDetails() {
  const { view, dismissError } = useAgentLive();
  const { can } = useAuth();
  const [stopping, setStopping] = useState(false);
  const task = view.current;

  const stop = async () => {
    if (!task) return;
    setStopping(true);
    try {
      await cancelTask(task.id);
    } finally {
      setStopping(false);
    }
  };

  return (
    <div className="agent-details">
      <Row label="Status">
        <span className={`mode mode-${view.mode}`}>
          <i />
          {MODE_LABEL[view.mode]}
        </span>
      </Row>
      <Row label="Current task">{task ? task.command || intentLabel(task.intent) : <span className="dim">None</span>}</Row>
      {task?.skill && <Row label="Agent at work">{agentName(task.skill)}</Row>}
      <Row label="Activity">{view.activity}</Row>
      {task && task.progress !== null && (
        <Row label="Progress">
          <Progress value={task.progress} />
          <small className="dim">{task.progress}% · reported by the agent</small>
        </Row>
      )}
      {view.queued > 0 && <Row label="Queue">{view.queued} more waiting</Row>}
      <Row label="Last completed">
        {view.lastCompleted ? (
          <>
            {view.lastCompleted.command || intentLabel(view.lastCompleted.intent)}{" "}
            <small className="dim">{ago(view.lastCompleted.updatedAt ?? view.lastCompleted.createdAt)}</small>
            {view.lastCompleted.postId && (
              <>
                {" · "}
                <Link to={`/posts?post=${encodeURIComponent(view.lastCompleted.postId)}`}>open post</Link>
              </>
            )}
          </>
        ) : (
          <span className="dim">Nothing yet</span>
        )}
      </Row>
      {view.failure && (
        <div className="fp-error">
          <strong>Error</strong>
          <p>{view.failure.error}</p>
          <button type="button" className="px-btn" onClick={dismissError}>
            Dismiss
          </button>
        </div>
      )}
      {task && can("run_agents") && (
        <button type="button" className="px-btn px-btn-danger" disabled={stopping} onClick={() => void stop()}>
          {stopping ? "Stopping…" : "Stop task"}
        </button>
      )}
    </div>
  );
}

/** One row per specialist agent; status comes from its own real events. */
export function TeamRoster({ modes, onSelect }: { modes: Record<WorkerId, WorkerMode>; onSelect: (id: WorkerId) => void }) {
  const { state } = useAgentLive();
  return (
    <ul className="roster" aria-label="AMY's team">
      {WORKERS.map((w) => {
        const mode = modes[w.id];
        return (
          <li key={w.id}>
            <button type="button" onClick={() => onSelect(w.id)} title={w.role}>
              <span className={`roster-avatar mode-${mode}`}>
                <PixelAvatar size={24} look={w.look} />
              </span>
              <span className="roster-text">
                <strong>{w.name}</strong>
                <small>{mode === "idle" ? w.role : workerActivity(w, { ...state.team[w.id], mode })}</small>
              </span>
              <span className={`roster-mode mode-${mode}`}>{WORKER_MODE_LABEL[mode]}</span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

export function AgentPanel({
  onOpen,
  onWorker,
  modes,
}: {
  onOpen: () => void;
  onWorker: (id: WorkerId) => void;
  modes: Record<WorkerId, WorkerMode>;
}) {
  const { workspace } = useAuth();
  const { view } = useAgentLive();
  const busy = Object.values(modes).filter((m) => m === "working").length;
  return (
    <FloatingPanel
      title={`TEAM · ${busy} working`}
      className="pg-agent"
      actions={
        <button type="button" className="fp-link" onClick={onOpen}>
          details
        </button>
      }
    >
      <button type="button" className="agent-id" onClick={onOpen}>
        <span className={`agent-avatar mode-${view.mode}`}>
          <PixelAvatar />
        </span>
        <span className="agent-id-text">
          <strong>AMY · lead</strong>
          <small>{workspace?.name}</small>
          <small className={`mode mode-${view.mode}`}>
            <i />
            {MODE_LABEL[view.mode]} — {view.activity}
          </small>
        </span>
      </button>
      <TeamRoster modes={modes} onSelect={onWorker} />
    </FloatingPanel>
  );
}
