import { useCallback, useEffect, useState } from "react";

import { Link } from "../../app/router";
import { Badge, errorMessage, Notice, TextField } from "../../components/ui/Form";
import { browserTimeZone } from "../../services/api/amy";
import {
  createRecurring,
  deleteRecurring,
  getBestTimes,
  getPillars,
  listRecurring,
  runRecurring,
  startAutopilot,
  updateRecurring,
} from "../../services/api/planning";
import type {
  BestTimes,
  Frequency,
  PillarsResult,
  PlannedEntry,
  PlannedPost,
  RecurringAction,
  RecurringRule,
} from "../../types/planning";
import { formatDateTime } from "../../utils/time";
import { waitForTask } from "../../utils/waitForTask";

export const DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const LONG_TASK_MS = 30 * 60_000;

export function WeekdayPicker({
  value,
  onChange,
  max = 7,
  disabled,
  label = "Days",
}: {
  value: number[];
  onChange: (days: number[]) => void;
  max?: number;
  disabled?: boolean;
  label?: string;
}) {
  const toggle = (day: number) => {
    if (value.includes(day)) onChange(value.filter((d) => d !== day));
    else if (value.length < max) onChange([...value, day].sort());
  };
  return (
    <div className="field">
      <span className="field-label">{label}</span>
      <div className="segmented" role="group" aria-label={label}>
        {DAY_NAMES.map((name, day) => (
          <label key={name} className={`segment${value.includes(day) ? " selected" : ""}`}>
            <input type="checkbox" checked={value.includes(day)} onChange={() => toggle(day)} disabled={disabled} />
            {name}
          </label>
        ))}
      </div>
    </div>
  );
}

/** "Plan 4 weeks": drafts (+ posters) for the chosen days; they wait for approval. */
export function AutopilotPanel({ canRun, onDone }: { canRun: boolean; onDone: () => void }) {
  const [weeks, setWeeks] = useState(4);
  const [days, setDays] = useState<number[]>([1, 3]);
  const [time, setTime] = useState("09:00");
  const [posters, setPosters] = useState(true);
  const [background, setBackground] = useState<"brand" | "ai">("brand");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<PlannedEntry[] | null>(null);
  const timezone = browserTimeZone();
  const count = weeks * days.length;

  const run = async () => {
    setRunning(true);
    setError("");
    setResult(null);
    try {
      const { task_id } = await startAutopilot({
        weeks,
        weekdays: days,
        time,
        timezone,
        with_posters: posters,
        background,
      });
      const task = await waitForTask(task_id, LONG_TASK_MS);
      if (task.status !== "COMPLETED") throw new Error(task.error || "The plan stopped before it finished.");
      setResult((task.result as { plan?: PlannedEntry[] })?.plan ?? []);
      onDone();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="panel card form">
      <h2>Plan posts (autopilot)</h2>
      <p className="muted small">
        AMY writes posts for the dates below, rotating your content pillars. They wait for approval: nothing is
        scheduled or published until you approve and schedule each one.
      </p>
      <div className="form-row">
        <label className="field">
          <span className="field-label">Weeks</span>
          <select value={weeks} onChange={(e) => setWeeks(Number(e.target.value))} disabled={running}>
            {[1, 2, 3, 4, 6, 8].map((n) => (
              <option key={n} value={n}>
                {n} {n === 1 ? "week" : "weeks"}
              </option>
            ))}
          </select>
        </label>
        <TextField label={`Time (${timezone})`} type="time" value={time} onChange={setTime} disabled={running} />
      </div>
      <WeekdayPicker label="Posting days" value={days} onChange={setDays} max={5} disabled={running} />
      <label className="check">
        <input type="checkbox" checked={posters} onChange={(e) => setPosters(e.target.checked)} disabled={running} />
        Also make a poster for each post
      </label>
      {posters && (
        <label className="field">
          <span className="field-label">Poster background</span>
          <select value={background} onChange={(e) => setBackground(e.target.value as "brand" | "ai")} disabled={running}>
            <option value="brand">Brand colours (fast)</option>
            <option value="ai">AI image (slow: about a minute per poster)</option>
          </select>
        </label>
      )}
      {error && <Notice kind="error">{error}</Notice>}
      <div className="form-actions">
        <button
          className="btn btn-primary"
          type="button"
          onClick={() => void run()}
          disabled={!canRun || running || days.length === 0 || count > 40}
        >
          {running ? `Writing ${count} posts…` : `Plan ${count} posts`}
        </button>
      </div>
      {count > 40 && <p className="field-hint">At most 40 posts per plan.</p>}
      {running && <p className="field-hint">You can leave this page; AMY keeps working and notifies approvers when done.</p>}
      {result && (
        <Notice kind="success">
          {result.length} posts planned and sent for approval. Review them in the list below or in{" "}
          <Link to="/posts">Posts</Link>.
        </Notice>
      )}
    </div>
  );
}

export function PlannedList({ planned }: { planned: PlannedPost[] }) {
  if (planned.length === 0) return null;
  return (
    <div className="panel card">
      <h2>Planned posts</h2>
      <p className="muted small">Approve a post, then schedule it at its planned time in Posts.</p>
      <ul className="schedule-list">
        {planned.map((post) => (
          <li key={post.id}>
            <div>
              <Link to={`/posts?post=${encodeURIComponent(post.id)}`}>
                <strong>{post.title || "Untitled post"}</strong>
              </Link>
              <span className="muted small">
                {formatDateTime(post.planned_at)}
                {post.pillar ? ` · ${post.pillar}` : ""}
              </span>
            </div>
            <Badge tone={post.status === "APPROVED" ? "ok" : post.status === "SCHEDULED" ? "info" : "warn"}>
              {post.status === "REVIEW" ? "needs approval" : post.status.toLowerCase()}
            </Badge>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function PillarsCard({ refresh }: { refresh: number }) {
  const [data, setData] = useState<PillarsResult | null>(null);
  useEffect(() => {
    getPillars()
      .then(setData)
      .catch(() => setData(null));
  }, [refresh]);
  if (!data) return null;
  return (
    <div className="panel card">
      <h2>Content pillars</h2>
      {data.pillars.length === 0 ? (
        <p className="muted small">
          Add content pillars in <Link to="/settings/company">Company settings</Link> so AMY can rotate topics.
        </p>
      ) : (
        <>
          <ul className="pillar-list">
            {data.pillars.map((p) => (
              <li key={p.pillar}>
                <span>{p.pillar}</span>
                <span className="muted small">{p.posts} recent posts</span>
              </li>
            ))}
          </ul>
          <p className="field-hint">Next up: {data.next.join(" → ")}</p>
        </>
      )}
    </div>
  );
}

export function BestTimesCard({ refresh }: { refresh: number }) {
  const [data, setData] = useState<BestTimes | null>(null);
  useEffect(() => {
    getBestTimes(browserTimeZone())
      .then(setData)
      .catch(() => setData(null));
  }, [refresh]);
  if (!data) return null;
  return (
    <div className="panel card">
      <h2>When to post</h2>
      <Badge tone={data.basis === "your_data" ? "ok" : "muted"}>
        {data.basis === "your_data" ? "From your results" : "General guidance"}
      </Badge>
      <p className="small">{data.note}</p>
      {data.basis === "your_data" ? (
        <div className="best-times">
          <div>
            <span className="field-label">Best days</span>
            <ol>
              {data.weekdays.slice(0, 3).map((b) => (
                <li key={b.label}>
                  {b.label} <span className="muted small">· avg {b.avg_engagement} · {b.posts} posts</span>
                </li>
              ))}
            </ol>
          </div>
          <div>
            <span className="field-label">Best times ({data.timezone})</span>
            <ol>
              {data.times.slice(0, 3).map((b) => (
                <li key={b.label}>
                  {b.label} <span className="muted small">· avg {b.avg_engagement} · {b.posts} posts</span>
                </li>
              ))}
            </ol>
          </div>
        </div>
      ) : (
        <p className="field-hint">
          Results recorded: {data.measured_posts} of {data.needed} needed ({data.published_posts} published). Add the
          reactions, comments and reposts of published posts in Posts.
        </p>
      )}
    </div>
  );
}

const FREQ_LABEL: Record<Frequency, string> = { daily: "Every day", weekly: "Every week", monthly: "Every month" };

function describe(rule: RecurringRule): string {
  const when =
    rule.frequency === "weekly"
      ? `${FREQ_LABEL.weekly} on ${DAY_NAMES[rule.weekday ?? 0]}`
      : rule.frequency === "monthly"
        ? `${FREQ_LABEL.monthly} on day ${rule.day ?? 1}`
        : FREQ_LABEL.daily;
  return `${when} at ${rule.time} (${rule.timezone})`;
}

/** Recurring tasks: a research/post command or a weekly content plan. Never publishes. */
export function RecurringPanel({ canRun }: { canRun: boolean }) {
  const [rules, setRules] = useState<RecurringRule[] | null>(null);
  const [action, setAction] = useState<RecurringAction>("command");
  const [command, setCommand] = useState("");
  const [frequency, setFrequency] = useState<Frequency>("weekly");
  const [weekday, setWeekday] = useState(0);
  const [day, setDay] = useState(1);
  const [time, setTime] = useState("08:00");
  const [planDays, setPlanDays] = useState<number[]>([1, 3]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      setRules(await listRecurring());
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const act = async (work: () => Promise<unknown>, done = "") => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await work();
      if (done) setNotice(done);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const create = () =>
    act(async () => {
      await createRecurring({
        action,
        command: action === "command" ? command.trim() : undefined,
        plan: action === "content_plan" ? { weekdays: planDays, time: "09:00", with_posters: true, background: "brand" } : undefined,
        frequency,
        weekday,
        day,
        time,
        timezone: browserTimeZone(),
      });
      setCommand("");
    }, "Recurring task saved.");

  return (
    <div className="panel card form">
      <h2>Recurring tasks</h2>
      <p className="muted small">AMY runs these on a schedule. They can research or write drafts, never publish.</p>
      {error && <Notice kind="error">{error}</Notice>}
      {notice && <Notice kind="success">{notice}</Notice>}
      {rules && rules.length > 0 && (
        <ul className="schedule-list">
          {rules.map((rule) => (
            <li key={rule.id}>
              <div>
                <strong>{rule.name}</strong>
                <span className="muted small">
                  {describe(rule)} · next {formatDateTime(rule.next_run_at)}
                </span>
                {rule.last_error && <span className="error-text small">{rule.last_error}</span>}
              </div>
              {canRun && (
                <div className="row-actions">
                  <button
                    className="btn btn-small"
                    type="button"
                    disabled={busy}
                    onClick={() => void act(() => runRecurring(rule.id), "Started. Follow it in the Playground.")}
                  >
                    Run now
                  </button>
                  <button
                    className="btn btn-small"
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      void act(() => updateRecurring(rule.id, { status: rule.status === "ACTIVE" ? "PAUSED" : "ACTIVE" }))
                    }
                  >
                    {rule.status === "ACTIVE" ? "Pause" : "Resume"}
                  </button>
                  <button
                    className="btn btn-small btn-ghost-danger"
                    type="button"
                    disabled={busy}
                    onClick={() => window.confirm("Delete this recurring task?") && void act(() => deleteRecurring(rule.id))}
                  >
                    Delete
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {rules && rules.length === 0 && <p className="muted small">No recurring tasks yet.</p>}
      {canRun && (
        <div className="recurring-form">
          <label className="field">
            <span className="field-label">What</span>
            <select value={action} onChange={(e) => setAction(e.target.value as RecurringAction)} disabled={busy}>
              <option value="command">A command (research, post, keywords…)</option>
              <option value="content_plan">Plan next week's posts</option>
              <option value="trend_scan">Trend radar (news + post ideas)</option>
              <option value="competitor_watch">Competitor watch (Research page)</option>
            </select>
          </label>
          {action === "command" ? (
            <TextField
              label="Command"
              value={command}
              onChange={setCommand}
              placeholder="e.g. research retail AI trends"
              maxLength={500}
              disabled={busy}
            />
          ) : action === "content_plan" ? (
            <WeekdayPicker label="Post on" value={planDays} onChange={setPlanDays} max={5} disabled={busy} />
          ) : null}
          <div className="form-row">
            <label className="field">
              <span className="field-label">Repeat</span>
              <select value={frequency} onChange={(e) => setFrequency(e.target.value as Frequency)} disabled={busy}>
                {(Object.keys(FREQ_LABEL) as Frequency[]).map((f) => (
                  <option key={f} value={f}>
                    {FREQ_LABEL[f]}
                  </option>
                ))}
              </select>
            </label>
            {frequency === "weekly" && (
              <label className="field">
                <span className="field-label">On</span>
                <select value={weekday} onChange={(e) => setWeekday(Number(e.target.value))} disabled={busy}>
                  {DAY_NAMES.map((name, i) => (
                    <option key={name} value={i}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {frequency === "monthly" && (
              <TextField
                label="Day of month (1–28)"
                type="number"
                value={String(day)}
                onChange={(v) => setDay(Math.min(28, Math.max(1, Number(v) || 1)))}
                disabled={busy}
              />
            )}
          </div>
          <TextField label={`Time (${browserTimeZone()})`} type="time" value={time} onChange={setTime} disabled={busy} />
          <div className="form-actions">
            <button
              className="btn btn-primary"
              type="button"
              onClick={() => void create()}
              disabled={busy || (action === "command" ? command.trim().length < 3 : action === "content_plan" && planDays.length === 0)}
            >
              Add recurring task
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
