import { useEffect, useRef, useState } from "react";

import { Link } from "../../../app/router";
import { assetUrl } from "../../../services/api/creative";

import { QUICK_COMMANDS } from "../../../constants/agents";
import { useAuth } from "../../../contexts/AuthContext";
import { useCommandCenter } from "../../../contexts/CommandCenterContext";

/** Terminal-style input to give AMY a task (POST /amy/command). */
export function CommandConsole() {
  const { messages, listening, runCommand, startVoice } = useCommandCenter();
  const { can } = useAuth();
  const [command, setCommand] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const allowed = can("run_agents");
  const replies = messages.filter((m) => m.sender === "amy").slice(-2);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        input.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const submit = () => {
    const text = command;
    setCommand("");
    void runCommand(text);
  };

  return (
    <section className="pg-console" aria-label="Give AMY a task">
      <div className="console-log" aria-live="polite">
        {replies.map((m, i) => (
          <div key={`${i}-${m.text}`}>
            <p>
              <span>amy</span> {m.text}
            </p>
            {m.poster && (
              <div className="console-poster">
                <img src={assetUrl(m.poster.assetId, "png")} alt="Finished poster" />
                <Link to={`/create?post=${encodeURIComponent(m.poster.postId)}`} className="px-btn">
                  Edit poster
                </Link>
              </div>
            )}
          </div>
        ))}
      </div>
      <form
        className="console-line"
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        <span className="prompt" aria-hidden="true">
          you ›
        </span>
        <input
          ref={input}
          aria-label="Command"
          value={command}
          disabled={!allowed}
          onChange={(event) => setCommand(event.target.value)}
          placeholder={allowed ? "Give AMY a task — e.g. write a post about our new product" : "Viewers can't give tasks"}
        />
        <button
          type="button"
          className={`console-mic ${listening ? "on" : ""}`}
          onClick={startVoice}
          aria-label="Speak"
          title="Speak instead of typing"
          disabled={!allowed}
        >
          ◉
        </button>
        <button type="submit" className="px-btn px-btn-primary" disabled={!allowed}>
          Run ↵
        </button>
      </form>
      <div className="console-chips">
        {QUICK_COMMANDS.map((q) => (
          <button key={q.label} type="button" disabled={!allowed} onClick={() => void runCommand(q.command)}>
            {q.label}
          </button>
        ))}
      </div>
    </section>
  );
}
