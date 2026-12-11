import { useState } from "react";

import type { FeedItem } from "../agentModel";
import { useAgentLive } from "../AgentLiveContext";
import { clock } from "../format";

const ICON: Record<FeedItem["kind"], string> = {
  received: "▸",
  started: "▶",
  skill: "◆",
  progress: "·",
  done: "✓",
  failed: "!",
  cancelled: "■",
  post: "↗",
};

/** Real events from the agent, newest first. */
export function ActivityFeed({ onSelect }: { onSelect: (item: FeedItem) => void }) {
  const { state } = useAgentLive();
  // Starts folded on small screens so the office stays visible.
  const [open, setOpen] = useState(() => typeof window === "undefined" || window.innerWidth > 900);

  return (
    <section className={`fp pg-feed ${open ? "" : "collapsed"}`} aria-label="Activity">
      <header className="fp-head">
        <span className="fp-title">
          ACTIVITY <i className={`live-dot ${state.connected ? "on" : ""}`} /> {state.connected ? "live" : "offline"}
        </span>
        <button type="button" className="fp-x" onClick={() => setOpen(!open)} aria-expanded={open} aria-label="Toggle activity">
          {open ? "–" : "+"}
        </button>
      </header>
      {open && (
        <ol className="feed">
          {state.feed.length === 0 && <li className="feed-empty">No activity since this page opened. Give AMY a task below.</li>}
          {state.feed.map((item) => (
            <li key={item.id}>
              <button type="button" className={`feed-item kind-${item.kind}`} onClick={() => onSelect(item)}>
                <span className="feed-icon">{ICON[item.kind]}</span>
                <span className="feed-text">
                  <strong>{item.title}</strong>
                  {item.detail && <small>{item.detail}</small>}
                </span>
                <time>{clock(item.at)}</time>
              </button>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
