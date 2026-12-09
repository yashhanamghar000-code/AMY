import { AGENTS } from "../../../constants/agents";
import { useCommandCenter } from "../../../contexts/CommandCenterContext";

export function AgentWorld() {
  const { activeAgent, systemState, runCommand } = useCommandCenter();

  return (
    <div className="agent-world">
      <div className="orbit orbit-1" />
      <div className="orbit orbit-2" />
      <div className="orbit orbit-3" />

      {[1, 2, 3, 4, 5, 6].map((n) => (
        <div key={n} className={`connection connection-${n}`} />
      ))}

      <div className={`amy-core ${activeAgent ? "core-working" : ""}`}>
        <div className="core-glow" />
        <div className="core-inner">
          <span>AMY</span>
          <small>{systemState}</small>
        </div>
      </div>

      {AGENTS.map((agent) => {
        const active = activeAgent === agent.id;

        return (
          <div
            key={agent.id}
            className={`agent-node node-${agent.position} ${active ? "node-active" : ""}`}
            onClick={() => void runCommand(`Activate ${agent.name} agent`)}
          >
            <div className="node-circle">
              <span>{agent.icon}</span>
            </div>
            <div className="node-label">
              <strong>{agent.name}</strong>
              <span>{active ? "WORKING" : "IDLE"}</span>
            </div>
          </div>
        );
      })}

      <div className="world-scan" />
    </div>
  );
}
