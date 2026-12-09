import { StatusDot } from "../../../components/ui/StatusDot";
import { useState } from "react";

import { QUICK_COMMANDS } from "../../../constants/agents";
import { useCommandCenter } from "../../../contexts/CommandCenterContext";

export function ChatPanel() {
  const { messages, listening, runCommand, startVoice } = useCommandCenter();
  const [command, setCommand] = useState("");

  const submit = () => {
    const text = command;
    setCommand("");
    void runCommand(text);
  };

  return (
    <aside className="chat-panel panel">
      <div className="chat-header">
        <div>
          <div className="eyebrow">ASSISTANT</div>
          <h2>AMY</h2>
        </div>
        <div className="chat-online">
          <StatusDot />
          ONLINE
        </div>
      </div>

      <div className="chat-messages" aria-live="polite">
        {messages.map((message, index) => (
          <div key={index} className={`message-row ${message.sender === "user" ? "user-row" : ""}`}>
            <div className={`message ${message.sender === "user" ? "user-message" : ""}`}>{message.text}</div>
          </div>
        ))}
      </div>

      <div className="suggestions">
        {QUICK_COMMANDS.map((quick) => (
          <button key={quick.label} type="button" onClick={() => void runCommand(quick.command)}>
            {quick.label}
          </button>
        ))}
      </div>

      <div className="command-box">
        <textarea
          aria-label="Command"
          value={command}
          onChange={(event) => setCommand(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              submit();
            }
          }}
          placeholder="Tell AMY what to do..."
          rows={3}
        />

        <div className="command-actions">
          <button
            type="button"
            className={`mic-button ${listening ? "listening" : ""}`}
            onClick={startVoice}
            title="Voice command"
          >
            {listening ? "◉" : "🎙"}
          </button>
          <button type="button" className="send-button" onClick={submit}>
            SEND ↗
          </button>
        </div>
      </div>
    </aside>
  );
}
