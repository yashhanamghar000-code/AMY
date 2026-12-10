import { useState } from "react";

import { Link } from "../../../app/router";
import { useAuth } from "../../../contexts/AuthContext";
import { cancelTask } from "../../../services/api/tasks";
import { MODE_LABEL, intentLabel, skillLabel } from "../agentModel";
import { useAgentLive } from "../AgentLiveContext";
import { ago } from "../format";
import { FloatingPanel, Progress, Row } from "./FloatingPanel";
import { PixelAvatar } from "./PixelAvatar";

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
      {task?.skill && <Row label="Skill">{skillLabel(task.skill)}</Row>}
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

export function AgentPanel({ onOpen }: { onOpen: () => void }) {
  const { workspace } = useAuth();
  const { view } = useAgentLive();
  return (
    <FloatingPanel
      title="AGENT"
      className="pg-agent"
      actions={
        <button type="button" className="fp-link" onClick={onOpen}>
          details
        </button>
      }
    >
      <div className="agent-id">
        <span className={`agent-avatar mode-${view.mode}`}>
          <PixelAvatar />
        </span>
        <div>
          <strong>AMY</strong>
          <small>AI marketing agent · {workspace?.name}</small>
        </div>
      </div>
      <AgentDetails />
    </FloatingPanel>
  );
}
