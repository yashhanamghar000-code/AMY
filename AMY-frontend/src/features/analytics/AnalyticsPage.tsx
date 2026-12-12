import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Link } from "../../app/router";
import { Badge, errorMessage, Loading, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { browserTimeZone } from "../../services/api/amy";
import { createExperiment, deleteExperiment, getAnalyticsInsights, getAnalyticsOverview, listExperiments } from "../../services/api/analytics";
import { listPosts } from "../../services/api/content";
import { assetUrl } from "../../services/api/creative";
import type { AnalyticsInsights, AnalyticsOverview, AnalyticsPostRow, AnalyticsWeek, ExperimentVerdict, PosterExperiment } from "../../types/analytics";
import type { Post } from "../../types/content";
import { formatDateTime } from "../../utils/time";

const fmt = (value: number | null | undefined) => (value === null || value === undefined ? "—" : value.toLocaleString());

function StatTile({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="stat-tile">
      <span className="stat-label">{label}</span>
      <strong className="stat-value">{value}</strong>
      {hint && <span className="muted small">{hint}</span>}
    </div>
  );
}

/** Engagement per week (one series, so no legend). Each bar has a hover tooltip; the table below is the table view. */
export function WeeklyChart({ weeks }: { weeks: AnalyticsWeek[] }) {
  const max = Math.max(1, ...weeks.map((w) => w.engagement));
  const label = (w: AnalyticsWeek) =>
    `Week of ${w.week_start}: ${w.engagement} engagements from ${w.measured} measured of ${w.published} published post(s)`;
  return (
    <figure className="week-chart" aria-label="Engagement per week">
      <div className="week-bars">
        {weeks.map((week) => (
          <div key={week.week_start} className="week-col" title={label(week)} aria-label={label(week)} role="img">
            {week.engagement > 0 && <span className="week-value">{week.engagement}</span>}
            <span className="week-bar" style={{ height: `${(week.engagement / max) * 100}%` }} />
          </div>
        ))}
      </div>
      <div className="week-axis">
        {weeks.map((week, i) => (
          <span key={week.week_start}>{i % 3 === 0 || i === weeks.length - 1 ? week.week_start.slice(5) : ""}</span>
        ))}
      </div>
      <figcaption className="muted small">Reactions + comments + reposts per week (weeks start Monday).</figcaption>
    </figure>
  );
}

function PostTable({ rows }: { rows: AnalyticsPostRow[] }) {
  return (
    <div className="table-scroll">
      <table className="table">
        <thead>
          <tr>
            <th>Post</th>
            <th>Published</th>
            <th>Poster</th>
            <th>Reactions</th>
            <th>Comments</th>
            <th>Reposts</th>
            <th>Impressions</th>
            <th>Rate</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td>
                <Link to={`/posts?post=${encodeURIComponent(row.id)}`}>{row.title}</Link>
              </td>
              <td>{formatDateTime(row.published_at)}</td>
              <td>{row.image_asset_id ? row.layout ?? "picture" : "—"}</td>
              <td>{fmt(row.metrics?.reactions)}</td>
              <td>{fmt(row.metrics?.comments)}</td>
              <td>{fmt(row.metrics?.reposts)}</td>
              <td>{fmt(row.metrics?.impressions)}</td>
              <td>{row.engagement_rate === null ? "—" : `${row.engagement_rate}%`}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Dashboard({ data }: { data: AnalyticsOverview }) {
  return (
    <div className="panel card">
      <h2>Post performance</h2>
      <p className="muted small">{data.source}</p>
      <div className="stat-tiles">
        <StatTile label="Published" value={fmt(data.published_posts)} hint={`${data.measured_posts} with results`} />
        <StatTile label="Avg engagement" value={fmt(data.avg_engagement)} hint="per measured post" />
        <StatTile label="Engagement rate" value={data.engagement_rate === null ? "—" : `${data.engagement_rate}%`} hint="posts with impressions" />
        <StatTile label="Reactions" value={fmt(data.totals.reactions)} />
        <StatTile label="Comments" value={fmt(data.totals.comments)} />
        <StatTile label="Reposts" value={fmt(data.totals.reposts)} />
      </div>
      {data.measured_posts > 0 ? (
        <>
          <WeeklyChart weeks={data.weeks} />
          <h3>Posts with results</h3>
          <PostTable rows={data.posts} />
        </>
      ) : (
        <Notice>No results recorded yet. Open a published post in Posts and type in its reactions, comments and reposts.</Notice>
      )}
      {data.unmeasured_posts.length > 0 && (
        <p className="muted small">
          Waiting for results:{" "}
          {data.unmeasured_posts.map((row, i) => (
            <span key={row.id}>
              {i > 0 && ", "}
              <Link to={`/posts?post=${encodeURIComponent(row.id)}`}>{row.title}</Link>
            </span>
          ))}
        </p>
      )}
    </div>
  );
}

function WhatWorks({ data }: { data: AnalyticsInsights }) {
  return (
    <div className="panel card">
      <h2>What works best</h2>
      <p className="muted small">{data.note}</p>
      {data.basis === "your_data" && (
        <>
          {data.findings.length > 0 ? (
            <ul className="findings">
              {data.findings.map((finding) => (
                <li key={finding.dimension}>{finding.text}</li>
              ))}
            </ul>
          ) : (
            <Notice>No group stands out clearly yet (at least 20% above your average with 2+ posts).</Notice>
          )}
          <details>
            <summary>All comparisons (average {data.avg_engagement})</summary>
            {data.dimensions
              .filter((dim) => dim.groups.length > 0)
              .map((dim) => (
                <div key={dim.key} className="insight-dim">
                  <h3>{dim.label}</h3>
                  <table className="table">
                    <tbody>
                      {dim.groups.map((group) => (
                        <tr key={group.value}>
                          <td>{group.value}</td>
                          <td>{group.posts} post(s)</td>
                          <td>avg {group.avg_engagement}</td>
                          <td>
                            {group.vs_average > 0 ? "+" : ""}
                            {group.vs_average}%
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
          </details>
        </>
      )}
    </div>
  );
}

const VERDICT: Record<ExperimentVerdict, { label: string; tone: string }> = {
  waiting: { label: "Waiting for results", tone: "muted" },
  winner: { label: "Winner found", tone: "ok" },
  leaning: { label: "Leaning (indicative)", tone: "warn" },
  too_close: { label: "Too close to call", tone: "info" },
  missing: { label: "Post deleted", tone: "danger" },
};

function Variant({ name, row, winner }: { name: string; row: AnalyticsPostRow | null; winner: boolean }) {
  if (!row) return <div className="ab-variant muted">Variant {name}: deleted</div>;
  return (
    <div className={`ab-variant${winner ? " ab-winner" : ""}`}>
      <span className="stat-label">
        Variant {name}
        {winner ? " · winner" : ""}
      </span>
      {row.image_asset_id ? (
        <img src={assetUrl(row.image_asset_id, "jpg")} alt={`Poster of variant ${name}`} loading="lazy" />
      ) : (
        <div className="ab-empty muted small">No poster yet</div>
      )}
      <Link to={`/create?post=${encodeURIComponent(row.id)}`}>{row.title}</Link>
      <span className="muted small">
        {row.status} · {row.engagement === null ? "no results" : `${row.engagement} engagements`}
        {row.engagement_rate !== null ? ` · ${row.engagement_rate}%` : ""}
      </span>
    </div>
  );
}

function PosterTests({ canEdit }: { canEdit: boolean }) {
  const [items, setItems] = useState<PosterExperiment[] | null>(null);
  const [posts, setPosts] = useState<Post[]>([]);
  const [postA, setPostA] = useState("");
  const [postB, setPostB] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [experiments, allPosts] = await Promise.all([listExperiments(), listPosts()]);
      setItems(experiments);
      setPosts(allPosts);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const act = async (work: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await work();
      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const create = (event: FormEvent) => {
    event.preventDefault();
    void act(async () => {
      await createExperiment({ post_a: postA, post_b: postB || undefined });
      setPostA("");
      setPostB("");
    });
  };

  return (
    <div className="panel card">
      <h2>A/B poster tests</h2>
      <p className="muted small">
        Compare two posts that differ in their poster. Publish them at similar times on similar days and record their
        results; with impressions AMY checks if the difference is more than chance.
      </p>
      {error && <Notice kind="error">{error}</Notice>}
      {canEdit && (
        <form className="form" onSubmit={create}>
          <div className="form-row">
            <label className="field">
              <span className="field-label">Post A</span>
              <select value={postA} onChange={(e) => setPostA(e.target.value)} disabled={busy}>
                <option value="">Choose a post…</option>
                {posts.map((post) => (
                  <option key={post.id} value={post.id}>
                    {post.title} ({post.status.toLowerCase()})
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span className="field-label">Post B</span>
              <select value={postB} onChange={(e) => setPostB(e.target.value)} disabled={busy}>
                <option value="">Copy of A (give it a new poster)</option>
                {posts
                  .filter((post) => post.id !== postA)
                  .map((post) => (
                    <option key={post.id} value={post.id}>
                      {post.title} ({post.status.toLowerCase()})
                    </option>
                  ))}
              </select>
            </label>
          </div>
          <div className="form-actions">
            <button className="btn btn-primary" type="submit" disabled={busy || !postA}>
              Start poster test
            </button>
          </div>
        </form>
      )}
      {!items && !error && <Loading />}
      {items && items.length === 0 && <p className="muted small">No poster tests yet.</p>}
      {items?.map((exp) => (
        <div key={exp.id} className="ab-test">
          <div className="ab-head">
            <strong>{exp.name}</strong>
            <Badge tone={VERDICT[exp.verdict].tone}>{VERDICT[exp.verdict].label}</Badge>
            {canEdit && (
              <button
                className="btn btn-small btn-ghost-danger"
                type="button"
                disabled={busy}
                onClick={() => window.confirm("Delete this poster test? The posts stay.") && void act(() => deleteExperiment(exp.id))}
              >
                Delete
              </button>
            )}
          </div>
          <div className="ab-variants">
            <Variant name="A" row={exp.variants.a} winner={exp.winner === "a"} />
            <Variant name="B" row={exp.variants.b} winner={exp.winner === "b"} />
          </div>
          <p className="muted small">{exp.note}</p>
        </div>
      ))}
    </div>
  );
}

export function AnalyticsPage() {
  const { can, workspace } = useAuth();
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [insights, setInsights] = useState<AnalyticsInsights | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const timezone = browserTimeZone();
    Promise.all([getAnalyticsOverview(timezone), getAnalyticsInsights(timezone)])
      .then(([o, i]) => {
        setOverview(o);
        setInsights(i);
      })
      .catch((err) => setError(errorMessage(err)));
  }, [workspace?.id]);

  return (
    <div className="page" key={workspace?.id}>
      <div className="page-header">
        <div>
          <p className="muted">How your published posts did, what they have in common, and poster A/B tests.</p>
        </div>
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      {!overview && !error && <Loading />}
      <div className="stack">
        {overview && <Dashboard data={overview} />}
        <div className="research-layout">
          {insights && <WhatWorks data={insights} />}
          <PosterTests canEdit={can("edit_posts")} />
        </div>
      </div>
    </div>
  );
}
