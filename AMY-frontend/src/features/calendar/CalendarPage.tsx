import { useCallback, useEffect, useMemo, useState } from "react";

import { Link } from "../../app/router";
import { Badge, errorMessage, Loading, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { cancelScheduled, listPosts, listScheduled } from "../../services/api/content";
import type { Post, ScheduledPost } from "../../types/content";
import { formatDateTime } from "../../utils/time";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const TONE: Record<string, string> = {
  SCHEDULED: "info",
  PUBLISHING: "info",
  PUBLISHED: "accent",
  FAILED: "danger",
  CANCELLED: "muted",
};

function dayKey(date: Date): string {
  return `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
}

/** Weeks (Mon–Sun) covering the month of `month`. */
export function monthGrid(month: Date): Date[][] {
  const first = new Date(month.getFullYear(), month.getMonth(), 1);
  const start = new Date(first);
  start.setDate(first.getDate() - ((first.getDay() + 6) % 7));
  const weeks: Date[][] = [];
  const cursor = new Date(start);
  do {
    const week: Date[] = [];
    for (let i = 0; i < 7; i += 1) {
      week.push(new Date(cursor));
      cursor.setDate(cursor.getDate() + 1);
    }
    weeks.push(week);
  } while (cursor.getMonth() === month.getMonth());
  return weeks;
}

export function CalendarPage() {
  const { can, workspace } = useAuth();
  const [items, setItems] = useState<ScheduledPost[] | null>(null);
  const [posts, setPosts] = useState<Record<string, Post>>({});
  const [month, setMonth] = useState(() => new Date());
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [scheduled, allPosts] = await Promise.all([listScheduled(), listPosts()]);
      setItems(scheduled.filter((item) => item.status !== "CANCELLED"));
      setPosts(Object.fromEntries(allPosts.map((post) => [post.id, post])));
      setError("");
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load, workspace?.id]);

  const byDay = useMemo(() => {
    const map = new Map<string, ScheduledPost[]>();
    for (const item of items ?? []) {
      const key = dayKey(new Date(item.scheduled_at));
      map.set(key, [...(map.get(key) ?? []), item]);
    }
    return map;
  }, [items]);

  const upcoming = (items ?? [])
    .filter((item) => item.status === "SCHEDULED")
    .sort((a, b) => a.scheduled_at.localeCompare(b.scheduled_at));
  const history = (items ?? [])
    .filter((item) => item.status !== "SCHEDULED")
    .sort((a, b) => b.scheduled_at.localeCompare(a.scheduled_at));

  const cancel = async (item: ScheduledPost) => {
    if (!window.confirm("Cancel this scheduled post? It goes back to Approved.")) {
      return;
    }
    try {
      await cancelScheduled(item.id);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const title = (item: ScheduledPost) => posts[item.post_id]?.title || item.post_title || "Post";
  const today = dayKey(new Date());

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <div className="eyebrow">PUBLISHING</div>
          <h1>Calendar</h1>
          <p className="muted">Approved posts you scheduled. AMY publishes them at the chosen time.</p>
        </div>
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      {!items && !error && <Loading />}

      {items && (
        <div className="calendar-layout">
          <div className="panel card">
            <div className="calendar-nav">
              <button className="btn" type="button" onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() - 1, 1))}>
                ‹
              </button>
              <strong>{month.toLocaleDateString([], { month: "long", year: "numeric" })}</strong>
              <button className="btn" type="button" onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() + 1, 1))}>
                ›
              </button>
            </div>
            <div className="calendar-grid">
              {WEEKDAYS.map((day) => (
                <div key={day} className="calendar-weekday">
                  {day}
                </div>
              ))}
              {monthGrid(month)
                .flat()
                .map((day) => (
                  <div
                    key={day.toISOString()}
                    className={`calendar-day ${day.getMonth() !== month.getMonth() ? "outside" : ""} ${dayKey(day) === today ? "today" : ""}`}
                  >
                    <span className="calendar-date">{day.getDate()}</span>
                    {(byDay.get(dayKey(day)) ?? []).map((item) => (
                      <Link key={item.id} to={`/posts?post=${encodeURIComponent(item.post_id)}`} className={`calendar-chip chip-${TONE[item.status] ?? "muted"}`}>
                        {new Date(item.scheduled_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} {title(item)}
                      </Link>
                    ))}
                  </div>
                ))}
            </div>
          </div>

          <div className="panel card">
            <h2>Upcoming</h2>
            {upcoming.length === 0 && (
              <p className="muted">
                Nothing scheduled. Approve a post in <Link to="/posts">Posts</Link> and pick a time.
              </p>
            )}
            <ul className="schedule-list">
              {upcoming.map((item) => (
                <li key={item.id}>
                  <div>
                    <strong>{title(item)}</strong>
                    <span className="muted small">{formatDateTime(item.scheduled_at)}</span>
                  </div>
                  {can("publish_posts") && (
                    <button className="btn btn-ghost-danger" type="button" onClick={() => void cancel(item)}>
                      Cancel
                    </button>
                  )}
                </li>
              ))}
            </ul>
            {history.length > 0 && (
              <>
                <h2>History</h2>
                <ul className="schedule-list">
                  {history.map((item) => (
                    <li key={item.id}>
                      <div>
                        <strong>{title(item)}</strong>
                        <span className="muted small">{formatDateTime(item.scheduled_at)}</span>
                        {item.error && <span className="error-text small">{item.error}</span>}
                      </div>
                      <Badge tone={TONE[item.status]}>{item.status.toLowerCase()}</Badge>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default CalendarPage;
