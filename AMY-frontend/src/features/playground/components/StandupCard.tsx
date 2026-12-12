import { useCallback, useEffect, useState } from "react";

import { Link } from "../../../app/router";
import { useAuth } from "../../../contexts/AuthContext";
import { useCommandCenter } from "../../../contexts/CommandCenterContext";
import { getStandup } from "../../../services/api/playground";
import type { Standup } from "../../../types/playground";

const SEEN_KEY = "amy.standup.seen";

function viewerTimezone(): string | undefined {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone;
  } catch {
    return undefined;
  }
}

/** Daily standup: AMY's summary of real records and a few suggested next tasks. Open once a day. */
export function StandupCard() {
  const { can } = useAuth();
  const { runCommand } = useCommandCenter();
  const [standup, setStandup] = useState<Standup | null>(null);
  const [error, setError] = useState(false);
  const [open, setOpen] = useState(false);

  const load = useCallback(async () => {
    try {
      const data = await getStandup(viewerTimezone());
      setStandup(data);
      setError(false);
      if (localStorage.getItem(SEEN_KEY) !== data.date) {
        localStorage.setItem(SEEN_KEY, data.date);
        setOpen(true);
      }
    } catch {
      setError(true);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (!standup && !error) return null;

  return (
    <section className={`fp pg-standup ${open ? "" : "collapsed"}`} aria-label="Daily standup">
      <header className="fp-head">
        <span className="fp-title">DAILY STANDUP</span>
        <button type="button" className="fp-x" onClick={() => setOpen(!open)} aria-expanded={open} aria-label="Toggle standup">
          {open ? "–" : "+"}
        </button>
      </header>
      {open && (
        <div className="fp-body standup-body">
          {error && !standup && <p className="muted">The standup could not be loaded.</p>}
          {standup && (
            <>
              <p className="standup-summary">{standup.summary}</p>
              {standup.suggestions.length > 0 && (
                <ul className="standup-tasks" aria-label="Suggested tasks">
                  {standup.suggestions.map((s) => (
                    <li key={s.id}>
                      {s.command && can("run_agents") ? (
                        <button type="button" onClick={() => void runCommand(s.command as string)}>
                          ▸ {s.text}
                        </button>
                      ) : s.link ? (
                        <Link to={s.link}>▸ {s.text}</Link>
                      ) : (
                        <span>▸ {s.text}</span>
                      )}
                    </li>
                  ))}
                </ul>
              )}
              <button type="button" className="standup-refresh" onClick={() => void load()}>
                Refresh
              </button>
            </>
          )}
        </div>
      )}
    </section>
  );
}
