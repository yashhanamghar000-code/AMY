import { useEffect, useState } from "react";

import { Link } from "../../../app/router";
import { listScheduled } from "../../../services/api/content";
import type { ScheduledPost } from "../../../types/content";
import { toDate } from "../../../utils/time";

/** Monday–Sunday of the week that contains `day`. */
export function weekDays(day: Date = new Date()): Date[] {
  const start = new Date(day.getFullYear(), day.getMonth(), day.getDate());
  start.setDate(start.getDate() - ((start.getDay() + 6) % 7));
  return Array.from(
    { length: 7 },
    (_, i) => new Date(start.getFullYear(), start.getMonth(), start.getDate() + i)
  );
}

const sameDay = (a: Date, b: Date) =>
  a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();

/** This week's scheduled and published posts. */
export function WeekCard({ refreshKey }: { refreshKey: number }) {
  const [items, setItems] = useState<ScheduledPost[]>([]);
  const days = weekDays();
  const today = new Date();

  useEffect(() => {
    let alive = true;
    listScheduled()
      .then((list) => alive && setItems(list.filter((s) => s.status !== "CANCELLED")))
      .catch(() => alive && setItems([]));
    return () => {
      alive = false;
    };
  }, [refreshKey]);

  return (
    <article className="tile tile-week">
      <div className="tile-head">
        <h3>This week</h3>
        <Link to="/calendar" className="tile-link">
          Calendar →
        </Link>
      </div>
      <div className="days">
        {days.map((day) => {
          const posts = items.filter((s) => {
            const at = toDate(s.scheduled_at);
            return at !== null && sameDay(at, day);
          });
          return (
            <div key={day.toISOString()} className={`day ${sameDay(day, today) ? "today" : ""}`}>
              <span>{day.toLocaleDateString([], { weekday: "short" })}</span>
              <b>{day.getDate()}</b>
              {posts.map((s) => (
                <Link
                  key={s.id}
                  to={`/posts?post=${encodeURIComponent(s.post_id)}`}
                  className={`day-chip ${s.status.toLowerCase()}`}
                  title={s.post_title}
                >
                  {toDate(s.scheduled_at)?.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}{" "}
                  {s.post_title || "Post"}
                </Link>
              ))}
            </div>
          );
        })}
      </div>
    </article>
  );
}
