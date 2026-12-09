import { StatusDot } from "../../../components/ui/StatusDot";
import { AGENTS } from "../../../constants/agents";
import { useCommandCenter } from "../../../contexts/CommandCenterContext";

export function TopBar() {
  const { systemState, liveConnected } = useCommandCenter();

  return (
    <header className="topbar">
      <div className="brand">
        <div className="brand-mark">A</div>
        <div>
          <div className="brand-name">CTons AMY</div>
          <div className="brand-subtitle">Autonomous Intelligence Workspace</div>
        </div>
      </div>

      <div className="topbar-center">
        <div className="system-pill" title={liveConnected ? "Live updates connected" : "Live updates offline"}>
          <StatusDot />
          SYSTEM ONLINE
        </div>
      </div>

      <div className="topbar-right">
        <div className="metric">
          <span>AGENTS</span>
          <strong>{String(AGENTS.length).padStart(2, "0")}</strong>
        </div>
        <div className="metric">
          <span>TASK</span>
          <strong>{systemState}</strong>
        </div>
        <button className="icon-button" type="button" aria-label="Settings">
          ⚙
        </button>
      </div>
    </header>
  );
}
