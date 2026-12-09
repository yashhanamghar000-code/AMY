import { StatusDot } from "../../../components/ui/StatusDot";
import { useCommandCenter } from "../../../contexts/CommandCenterContext";

export function BottomBar() {
  const { listening, activeAgentInfo } = useCommandCenter();

  return (
    <footer className="bottom-bar">
      <div>
        <StatusDot />
        AMY CORE
      </div>
      <div>{listening ? "LISTENING..." : "VOICE READY"}</div>
      <div>
        ACTIVE AGENT: <strong>{activeAgentInfo?.name || "NONE"}</strong>
      </div>
    </footer>
  );
}
