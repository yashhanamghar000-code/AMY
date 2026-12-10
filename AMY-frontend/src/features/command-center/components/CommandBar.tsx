import { useEffect, useRef, useState } from "react";

import { Icon } from "../../../components/ui/Icon";
import { QUICK_COMMANDS } from "../../../constants/agents";
import { useAuth } from "../../../contexts/AuthContext";
import { useCommandCenter } from "../../../contexts/CommandCenterContext";

/** Spotlight-style command bar: type (or speak) what AMY should do. ⌘K / Ctrl+K focuses it. */
export function CommandBar() {
  const { listening, systemState, runCommand, startVoice } = useCommandCenter();
  const { can } = useAuth();
  const [command, setCommand] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const allowed = can("run_agents");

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
    <section className="command">
      <form
        className={`command-bar ${systemState === "WORKING" ? "working" : ""}`}
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        <span className="command-icon">
          <Icon name="spark" />
        </span>
        <input
          ref={input}
          aria-label="Command"
          value={command}
          disabled={!allowed}
          onChange={(event) => setCommand(event.target.value)}
          placeholder={
            allowed
              ? "Tell AMY what to do — e.g. Write a post about our new product, with an image"
              : "Viewers can't run AI tasks"
          }
        />
        <kbd>⌘ K</kbd>
        <button
          type="button"
          className={`icon-button ${listening ? "listening" : ""}`}
          onClick={startVoice}
          title="Speak instead of typing"
          aria-label="Speak"
          disabled={!allowed}
        >
          <Icon name="mic" />
        </button>
        <button type="submit" className="run-button" disabled={!allowed}>
          Run ↵
        </button>
      </form>
      <div className="command-hints">
        <span>Try:</span>
        {QUICK_COMMANDS.map((quick) => (
          <button key={quick.label} type="button" disabled={!allowed} onClick={() => void runCommand(quick.command)}>
            {quick.label}
          </button>
        ))}
      </div>
    </section>
  );
}
