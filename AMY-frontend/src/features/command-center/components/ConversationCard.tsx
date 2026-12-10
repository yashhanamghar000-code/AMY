import { useEffect, useRef } from "react";

import { useCommandCenter } from "../../../contexts/CommandCenterContext";

/** What you asked and what AMY answered, plus the latest agent activity. */
export function ConversationCard() {
  const { messages, activities } = useCommandCenter();
  const list = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = list.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages.length]);

  return (
    <article className="tile tile-chat">
      <div className="tile-head">
        <h3>Conversation</h3>
        <span className="muted small">{activities.length} events</span>
      </div>
      <div className="chat" aria-live="polite" ref={list}>
        {messages.slice(-12).map((message, index) => (
          <div key={index} className={`bubble ${message.sender === "user" ? "me" : ""}`}>
            {message.text}
          </div>
        ))}
      </div>
      {activities[0] && (
        <div className="activity-line">
          <strong>{activities[0].agent}</strong>
          <span>{activities[0].text}</span>
          <time>{activities[0].time}</time>
        </div>
      )}
    </article>
  );
}
