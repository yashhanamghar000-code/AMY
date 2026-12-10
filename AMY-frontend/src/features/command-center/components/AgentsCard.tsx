import { AGENTS } from "../../../constants/agents";
import { useCommandCenter } from "../../../contexts/CommandCenterContext";

/** The specialist agents and which one is working now. */
export function AgentsCard() {
  const { activeAgent, systemState, liveConnected } = useCommandCenter();

  return (
    <article className="tile tile-agents">
      <div className="tile-head">
        <h3>Agents</h3>
        <span className={`live ${liveConnected ? "on" : ""}`}>{liveConnected ? "live" : "offline"}</span>
      </div>
      <ul className="agent-rows">
        {AGENTS.map((agent) => {
          const mine = activeAgent === agent.id;
          const state = !mine
            ? "idle"
            : systemState === "WORKING"
              ? "working"
              : systemState === "COMPLETED"
                ? "done"
                : systemState === "ERROR"
                  ? "error"
                  : "idle";
          const label = { idle: "ready", working: "working…", done: "done", error: "failed" }[state];
          return (
            <li key={agent.id} className={`agent-row ${state}`}>
              <i className="dot" />
              <span>
                <strong>{agent.name}</strong>
                <small>{agent.role}</small>
              </span>
              <em>{label}</em>
            </li>
          );
        })}
      </ul>
    </article>
  );
}
