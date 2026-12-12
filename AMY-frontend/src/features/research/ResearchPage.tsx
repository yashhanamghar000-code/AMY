import { useCallback, useEffect, useState, type FormEvent } from "react";

import { useRouter } from "../../app/router";
import { Badge, errorMessage, Loading, Notice, TextField } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { generatePost } from "../../services/api/content";
import {
  addWatch,
  checkWatches,
  deleteResearch,
  deleteWatch,
  generatePostFromResearch,
  getResearch,
  listCompetitorReports,
  listResearch,
  listTrendScans,
  listWatches,
  runTrendRadar,
  updateResearch,
} from "../../services/api/research";
import type { ResearchSource, SourceQuality } from "../../types/creative";
import type { CompetitorReport, CompetitorWatch, ResearchDetail, ResearchListItem, TrendScan } from "../../types/research";
import type { Task } from "../../types/tasks";
import { formatDateTime } from "../../utils/time";
import { waitForTask } from "../../utils/waitForTask";

const QUALITY_TONE: Record<SourceQuality["label"], string> = { high: "ok", medium: "warn", low: "muted" };

/** "High 85" badge; the reasons are the tooltip and listed below when asked. */
export function QualityBadge({ quality }: { quality?: SourceQuality | null }) {
  if (!quality) return null;
  return (
    <span title={quality.reasons.join(" · ")}>
      <Badge tone={QUALITY_TONE[quality.label]}>
        {quality.label} {quality.score}
      </Badge>
    </span>
  );
}

export function SourceList({ sources, showReasons = false }: { sources: ResearchSource[]; showReasons?: boolean }) {
  return (
    <ol className="sources">
      {sources.map((source) => (
        <li key={source.url}>
          <a href={source.url} target="_blank" rel="noopener noreferrer">
            {source.title || source.domain}
          </a>
          <span className="muted small">
            {" "}
            · {source.domain}
            {source.published_at ? ` · ${source.published_at.slice(0, 10)}` : ""}{" "}
          </span>
          <QualityBadge quality={source.quality} />
          {showReasons && source.quality && source.quality.reasons.length > 0 && (
            <span className="muted small quality-reasons">{source.quality.reasons.join(" · ")}</span>
          )}
        </li>
      ))}
    </ol>
  );
}

function postIdOf(task: Task): string | null {
  const agents = (task.result as { agents?: { content?: { post_id?: string } } } | null)?.agents;
  return agents?.content?.post_id ?? null;
}

/** Start a post task, wait for it and open the draft in Posts. */
function useWritePost() {
  const { navigate } = useRouter();
  const [writing, setWriting] = useState("");
  const [error, setError] = useState("");
  const write = async (key: string, start: () => Promise<{ task_id: string }>) => {
    setWriting(key);
    setError("");
    try {
      const { task_id } = await start();
      const task = await waitForTask(task_id);
      if (task.status !== "COMPLETED") throw new Error(task.error || "The content agent could not write this post.");
      const postId = postIdOf(task);
      navigate(postId ? `/posts?post=${encodeURIComponent(postId)}` : "/posts");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setWriting("");
    }
  };
  return { writing, error, write };
}

function ResearchLibrary({ canEdit, canRun }: { canEdit: boolean; canRun: boolean }) {
  const [items, setItems] = useState<ResearchListItem[] | null>(null);
  const [query, setQuery] = useState("");
  const [savedOnly, setSavedOnly] = useState(false);
  const [open, setOpen] = useState<ResearchDetail | null>(null);
  const [error, setError] = useState("");
  const { writing, error: writeError, write } = useWritePost();

  const load = useCallback(async (q: string, saved: boolean) => {
    try {
      setItems(await listResearch({ q, saved }));
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    void load("", savedOnly);
  }, [load, savedOnly]);

  const search = (event: FormEvent) => {
    event.preventDefault();
    void load(query, savedOnly);
  };

  const act = async (work: () => Promise<unknown>) => {
    setError("");
    try {
      await work();
      await load(query, savedOnly);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const show = (id: string) =>
    void (async () => {
      try {
        setOpen(open?.id === id ? null : await getResearch(id));
      } catch (err) {
        setError(errorMessage(err));
      }
    })();

  return (
    <div className="panel card">
      <h2>Research library</h2>
      <p className="muted small">Every research report AMY made. Save the good ones and write new posts from them.</p>
      <form className="inline-form" onSubmit={search}>
        <input aria-label="Search research" placeholder="Search topics…" value={query} onChange={(e) => setQuery(e.target.value)} />
        <button className="btn" type="submit">
          Search
        </button>
        <label className="check">
          <input type="checkbox" checked={savedOnly} onChange={(e) => setSavedOnly(e.target.checked)} /> Saved only
        </label>
      </form>
      {(error || writeError) && <Notice kind="error">{error || writeError}</Notice>}
      {!items && !error && <Loading />}
      {items && items.length === 0 && <p className="muted small">No research yet. Ask AMY to research a topic.</p>}
      {items && items.length > 0 && (
        <ul className="schedule-list research-list">
          {items.map((item) => (
            <li key={item.id}>
              <div>
                <strong>
                  {item.saved ? "★ " : ""}
                  {item.title}
                </strong>
                <span className="muted small">
                  {formatDateTime(item.created_at)} · {item.sources} sources ({item.high_quality_sources} high quality)
                  {item.posts ? ` · used in ${item.posts} post(s)` : ""}
                </span>
                {open?.id === item.id && (
                  <div className="research-detail">
                    {open.result.summary && <p>{open.result.summary}</p>}
                    {open.result.sources.length > 0 ? (
                      <SourceList sources={open.result.sources} showReasons />
                    ) : (
                      <p className="muted small">No web sources in this report.</p>
                    )}
                  </div>
                )}
              </div>
              <div className="row-actions">
                <button className="btn btn-small" type="button" onClick={() => show(item.id)}>
                  {open?.id === item.id ? "Hide" : "Open"}
                </button>
                {canRun && (
                  <button
                    className="btn btn-small btn-primary"
                    type="button"
                    disabled={Boolean(writing)}
                    onClick={() => void write(item.id, () => generatePostFromResearch(item.id))}
                  >
                    {writing === item.id ? "Writing…" : "Write post from this"}
                  </button>
                )}
                {canEdit && (
                  <>
                    <button
                      className="btn btn-small"
                      type="button"
                      onClick={() => void act(() => updateResearch(item.id, { saved: !item.saved }))}
                    >
                      {item.saved ? "Unsave" : "Save"}
                    </button>
                    <button
                      className="btn btn-small btn-ghost-danger"
                      type="button"
                      onClick={() => window.confirm("Delete this research report?") && void act(() => deleteResearch(item.id))}
                    >
                      Delete
                    </button>
                  </>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function TrendRadar({ canRun }: { canRun: boolean }) {
  const [scans, setScans] = useState<TrendScan[] | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const { writing, error: writeError, write } = useWritePost();

  const load = useCallback(async () => {
    try {
      setScans(await listTrendScans());
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const run = async () => {
    setRunning(true);
    setError("");
    try {
      const task = await waitForTask((await runTrendRadar()).task_id);
      if (task.status !== "COMPLETED") throw new Error(task.error || "The trend radar could not finish.");
      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setRunning(false);
    }
  };

  const latest = scans?.[0];
  return (
    <div className="panel card">
      <h2>Trend radar</h2>
      <p className="muted small">Today's news for your industry and pillars, with post ideas based on real articles.</p>
      {(error || writeError) && <Notice kind="error">{error || writeError}</Notice>}
      {canRun && (
        <div className="form-actions">
          <button className="btn btn-primary" type="button" onClick={() => void run()} disabled={running}>
            {running ? "Scanning the news…" : "Scan the news now"}
          </button>
        </div>
      )}
      {!scans && !error && <Loading />}
      {scans && !latest && <p className="muted small">No scans yet. Add a daily trend radar under Calendar → Recurring tasks.</p>}
      {latest && (
        <>
          <p className="muted small">Last scan {formatDateTime(latest.created_at)}</p>
          {latest.note && <Notice>{latest.note}</Notice>}
          {latest.ideas.length > 0 && (
            <>
              <h3>Post ideas</h3>
              <ul className="schedule-list">
                {latest.ideas.map((idea) => (
                  <li key={idea.source_url + idea.idea}>
                    <div>
                      <strong>{idea.idea}</strong>
                      <span className="muted small">
                        {idea.angle ? `${idea.angle} · ` : ""}from{" "}
                        <a href={idea.source_url} target="_blank" rel="noopener noreferrer">
                          {idea.source_title}
                        </a>
                      </span>
                    </div>
                    {canRun && (
                      <button
                        className="btn btn-small btn-primary"
                        type="button"
                        disabled={Boolean(writing)}
                        onClick={() => void write(idea.source_url, () => generatePost(idea.idea))}
                      >
                        {writing === idea.source_url ? "Writing…" : "Write post"}
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            </>
          )}
          {latest.items.length > 0 && (
            <>
              <h3>News found</h3>
              <SourceList sources={latest.items} />
            </>
          )}
        </>
      )}
    </div>
  );
}

function CompetitorWatchPanel({ canRun }: { canRun: boolean }) {
  const [watches, setWatches] = useState<CompetitorWatch[] | null>(null);
  const [reports, setReports] = useState<CompetitorReport[]>([]);
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [w, r] = await Promise.all([listWatches(), listCompetitorReports()]);
      setWatches(w);
      setReports(r);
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

  const add = (event: FormEvent) => {
    event.preventDefault();
    void act(async () => {
      await addWatch({ name: name.trim(), url: url.trim() });
      setName("");
      setUrl("");
    });
  };

  const check = () =>
    act(async () => {
      const task = await waitForTask((await checkWatches()).task_id);
      if (task.status !== "COMPLETED") throw new Error(task.error || "The competitor watch could not finish.");
    });

  const report = reports[0];
  return (
    <div className="panel card">
      <h2>Competitor watch</h2>
      <p className="muted small">AMY checks these sites or blogs and reports new posts. Only public pages are read.</p>
      {error && <Notice kind="error">{error}</Notice>}
      {watches && watches.length === 0 && <p className="muted small">No sites watched yet.</p>}
      {watches && watches.length > 0 && (
        <ul className="schedule-list">
          {watches.map((watch) => (
            <li key={watch.id}>
              <div>
                <strong>{watch.name}</strong>
                <span className="muted small">
                  {watch.url} · {watch.last_checked_at ? `checked ${formatDateTime(watch.last_checked_at)}` : "not checked yet"}
                </span>
                {watch.last_error && <span className="error-text small">{watch.last_error}</span>}
              </div>
              {canRun && (
                <button
                  className="btn btn-small btn-ghost-danger"
                  type="button"
                  disabled={busy}
                  onClick={() => void act(() => deleteWatch(watch.id))}
                >
                  Remove
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {canRun && (
        <form className="form" onSubmit={add}>
          <div className="form-row">
            <TextField label="Name" value={name} onChange={setName} placeholder="e.g. Rival Inc" maxLength={80} disabled={busy} />
            <TextField
              label="Website or blog URL"
              value={url}
              onChange={setUrl}
              placeholder="https://rival.example/blog"
              maxLength={500}
              disabled={busy}
            />
          </div>
          <div className="form-actions">
            <button className="btn" type="submit" disabled={busy || url.trim().length < 4}>
              Watch this site
            </button>
            <button className="btn btn-primary" type="button" disabled={busy || !watches?.length} onClick={() => void check()}>
              {busy ? "Working…" : "Check now"}
            </button>
          </div>
        </form>
      )}
      {report && (
        <>
          <h3>Latest report · {formatDateTime(report.created_at)}</h3>
          <p>{report.summary}</p>
          {report.watches.map((result) => (
            <div key={result.watch_id} className="watch-result">
              <strong>{result.name}</strong>{" "}
              {result.error ? (
                <span className="error-text small">{result.error}</span>
              ) : result.first_check ? (
                <span className="muted small">first check: saved {result.recent_items.length ? "the current posts" : "the page"}</span>
              ) : (
                <span className="muted small">{result.new_items.length} new</span>
              )}
              {result.new_items.length > 0 && (
                <ul>
                  {result.new_items.map((link) => (
                    <li key={link.url}>
                      <a href={link.url} target="_blank" rel="noopener noreferrer">
                        {link.title}
                      </a>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </>
      )}
    </div>
  );
}

export function ResearchPage() {
  const { can, workspace } = useAuth();
  return (
    <div className="page" key={workspace?.id}>
      <div className="page-header">
        <div>
          <p className="muted">Research reports, today's trends and what competitors publish. Sources show a quality score.</p>
        </div>
      </div>
      <div className="research-layout">
        <ResearchLibrary canEdit={can("edit_posts")} canRun={can("run_agents")} />
        <div className="stack">
          <TrendRadar canRun={can("run_agents")} />
          <CompetitorWatchPanel canRun={can("run_agents")} />
        </div>
      </div>
    </div>
  );
}
