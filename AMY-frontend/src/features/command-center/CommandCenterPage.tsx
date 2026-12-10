import { useCallback, useState } from "react";

import { useCommandCenter } from "../../contexts/CommandCenterContext";
import { AgentsCard } from "./components/AgentsCard";
import { CommandBar } from "./components/CommandBar";
import { ConversationCard } from "./components/ConversationCard";
import { DraftCard } from "./components/DraftCard";
import { UsageCard } from "./components/UsageCard";
import { WeekCard } from "./components/WeekCard";

/**
 * Home: one command bar for AMY, then a bento of what matters now —
 * the draft to review, the agents, usage, the conversation and this week.
 */
export function CommandCenterPage() {
  const { messages, systemState } = useCommandCenter();
  const [inReview, setInReview] = useState(0);
  const onCount = useCallback((n: number) => setInReview(n), []);
  // Every answer from AMY (task started, finished, failed) refreshes the tiles.
  const refreshKey = messages.length + (systemState === "WORKING" ? 0 : 1000);

  return (
    <div className="page home">
      <CommandBar />
      {inReview > 0 && (
        <p className="home-note">
          {inReview} {inReview === 1 ? "post needs" : "posts need"} your review
        </p>
      )}
      <div className="bento">
        <DraftCard refreshKey={refreshKey} onCount={onCount} />
        <AgentsCard />
        <UsageCard refreshKey={refreshKey} />
        <ConversationCard />
        <WeekCard refreshKey={refreshKey} />
      </div>
    </div>
  );
}

export default CommandCenterPage;
