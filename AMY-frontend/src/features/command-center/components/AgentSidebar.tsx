import { AGENTS } from "../../../constants/agents";
import { useCommandCenter } from "../../../contexts/CommandCenterContext";

export function AgentSidebar() {
  const { activeAgent, runCommand } = useCommandCenter();

  return (
    <aside className="sidebar panel">
      <div className="panel-heading">
        <span>AGENT NETWORK</span>
        <span className="mini-live">LIVE</span>
      </div>

      <div className="agent-list">
        {AGENTS.map((agent) => {
          const active = activeAgent === agent.id;

          return (
            <button
              key={agent.id}
              type="button"
              className={`agent-list-item ${active ? "selected" : ""}`}
              onClick={() => void runCommand(`Activate ${agent.name} agent`)}
            >
              <div className={`agent-icon ${active ? "active" : ""}`}>{agent.icon}</div>
              <div className="agent-list-copy">
                <strong>{agent.name}</strong>
                <span>{active ? "Working now..." : agent.role}</span>
              </div>
              <span className={`agent-state ${active ? "working" : ""}`}>{active ? "●" : "○"}</span>
            </button>
          );
        })}
      </div>

      <div className="sidebar-footer">
        <div className="footer-line">
          <span>Voice interface</span>
          <span className="on">ON</span>
        </div>
        <div className="footer-line">
          <span>Wake word</span>
          <span>READY</span>
        </div>
      </div>
    </aside>
  );
}
