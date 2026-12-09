import { useCommandCenter } from "../../contexts/CommandCenterContext";
import { ActivityFeed } from "./components/ActivityFeed";
import { AgentSidebar } from "./components/AgentSidebar";
import { AgentWorld } from "./components/AgentWorld";
import { BottomBar } from "./components/BottomBar";
import { ChatPanel } from "./components/ChatPanel";
import { TopBar } from "./components/TopBar";

/**
 * AMY command center: send commands (typed or voice), see which agent
 * runs and follow the task until it finishes.
 */
export function CommandCenterPage() {
  const { activeAgentInfo } = useCommandCenter();

  return (
    <>
      <TopBar />

      <section className="workspace">
        <AgentSidebar />

        <section className="center-stage">
          <div className="stage-header">
            <div>
              <div className="eyebrow">COMMAND CENTER</div>
              <h1>Agent Workspace</h1>
            </div>
            <div className="stage-status">
              <span className="pulse-ring" />
              {activeAgentInfo ? `${activeAgentInfo.name.toUpperCase()} ACTIVE` : "AWAITING COMMAND"}
            </div>
          </div>

          <AgentWorld />
          <ActivityFeed />
        </section>

        <ChatPanel />
      </section>

      <BottomBar />
    </>
  );
}

export default CommandCenterPage;
