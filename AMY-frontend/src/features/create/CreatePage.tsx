import { useCallback, useEffect, useState } from "react";

import { Link, useRouter } from "../../app/router";
import { errorMessage, ListField, Notice, TextArea, TextField } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { useCommandCenter } from "../../contexts/CommandCenterContext";
import { editPost, getPost } from "../../services/api/content";
import {
  assetUrl,
  generatePoster,
  getAsset,
  getCreativeOptions,
  renderPoster,
  startCampaign,
} from "../../services/api/creative";
import type { Post } from "../../types/content";
import type { CreativeOptions, CreativeResult, ModelStatus, PosterFormat, ResearchSummary } from "../../types/creative";
import { waitForTask } from "../../utils/waitForTask";
import { applyEvent, overallPercent, startProgress, type CampaignProgress } from "./campaignProgress";
import { readCampaignResult } from "./campaignResult";
import { ModelStatusCard } from "./ModelStatusCard";

const LONG_TASK_MS = 15 * 60_000; // first run loads both models from disk

interface PosterView {
  assetId: string;
  postId: string;
  headline: string;
  subtitle: string;
  cta: string;
  layout: string;
  ratio: string;
  version: number;
}

function Select({
  label,
  value,
  onChange,
  options,
  disabled,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { id: string; label: string }[];
  disabled?: boolean;
}) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)} disabled={disabled}>
        {options.map((o) => (
          <option key={o.id} value={o.id}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
}

function posterView(result: CreativeResult, fallbackRatio: string, fallbackLayout: string): PosterView {
  return {
    assetId: result.asset_id,
    postId: result.post_id,
    headline: result.headline ?? "",
    subtitle: result.subtitle ?? "",
    cta: result.cta ?? "",
    layout: result.layout ?? fallbackLayout,
    ratio: result.aspect_ratio ?? fallbackRatio,
    version: 0,
  };
}

/** Research a topic, write a post and design a poster, with live progress and editing. */
export function CreatePage() {
  const { can, workspace } = useAuth();
  const { subscribeEvents } = useCommandCenter();
  const canRun = can("run_agents");
  const canEdit = can("edit_posts");

  const [options, setOptions] = useState<CreativeOptions | null>(null);
  const [models, setModels] = useState<ModelStatus | null>(null);
  const [topic, setTopic] = useState("");
  const [urls, setUrls] = useState<string[]>([]);
  const [useSite, setUseSite] = useState(true);
  const [ratio, setRatio] = useState("1:1");
  const [layout, setLayout] = useState("bottom_band");
  const [style, setStyle] = useState("corporate");
  const [headline, setHeadline] = useState("");

  const [progress, setProgress] = useState<CampaignProgress | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [research, setResearch] = useState<ResearchSummary | null>(null);
  const [post, setPost] = useState<Post | null>(null);
  const [poster, setPoster] = useState<PosterView | null>(null);
  const [busy, setBusy] = useState<"" | "post" | "render" | "image">("");
  const [notice, setNotice] = useState("");

  // Opened from Posts / the Playground chat: /create?post=<id> edits that post's poster.
  const { search } = useRouter();
  const openPostId = search.get("post");
  useEffect(() => {
    if (!openPostId) return;
    let cancelled = false;
    (async () => {
      try {
        const loaded = await getPost(openPostId);
        if (cancelled) return;
        setPost(loaded);
        setTopic((current) => current || loaded.title || "");
        if (loaded.image_asset_id) {
          const asset = await getAsset(loaded.image_asset_id);
          if (cancelled) return;
          if (asset.asset_type === "poster" && asset.poster) {
            setPoster({
              assetId: asset.id,
              postId: loaded.id,
              headline: asset.poster.headline ?? "",
              subtitle: asset.poster.subtitle ?? "",
              cta: asset.poster.cta ?? "",
              layout: asset.poster.layout ?? "bottom_band",
              ratio: asset.poster.ratio ?? "1:1",
              version: 0,
            });
            if (asset.poster.style) setStyle(asset.poster.style);
          } else {
            setNotice("This post has an older image without editable text. Use “Create poster” to make one.");
          }
        }
      } catch (err) {
        if (!cancelled) setError(errorMessage(err));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [openPostId]);

  useEffect(() => {
    getCreativeOptions()
      .then(setOptions)
      .catch((err) => setError(errorMessage(err)));
  }, [workspace?.id]);

  // Live step updates for the running task.
  useEffect(
    () => subscribeEvents((event) => setProgress((current) => (current ? applyEvent(current, event) : current))),
    [subscribeEvents]
  );

  const onModels = useCallback((status: ModelStatus) => setModels(status), []);
  const modelsDown =
    !!models && !models.mock_mode && (!models.content_model.available || !models.image_model.available);

  const run = async () => {
    setError("");
    setNotice("");
    setResearch(null);
    setPost(null);
    setPoster(null);
    setRunning(true);
    setProgress(startProgress(null));
    try {
      const { task_id } = await startCampaign({
        topic: topic.trim(),
        urls: urls.map((u) => u.trim()).filter(Boolean),
        include_company_site: useSite,
        aspect_ratio: ratio,
        layout,
        style,
        headline: headline.trim() || undefined,
      });
      setProgress((current) => (current ? { ...current, taskId: task_id } : startProgress(task_id)));
      const task = await waitForTask(task_id, LONG_TASK_MS);
      const outcome = readCampaignResult(task);
      setResearch(outcome.research);
      if (outcome.postId) {
        setPost(await getPost(outcome.postId));
      }
      if (outcome.poster) {
        setPoster(posterView(outcome.poster, ratio, layout));
      }
      if (task.status !== "COMPLETED") {
        setError(task.error || "The campaign stopped before it finished.");
        setProgress((current) =>
          current && !current.finished
            ? applyEvent(current, { type: "task.failed", task_id, error: task.error ?? undefined })
            : current
        );
      } else {
        setProgress((current) => (current ? applyEvent(current, { type: "task.completed", task_id }) : current));
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setRunning(false);
    }
  };

  const savePost = async () => {
    if (!post) return;
    setBusy("post");
    setNotice("");
    try {
      const { title, hook, body, cta, hashtags } = post;
      setPost(await editPost(post.id, { title, hook, body, cta, hashtags }));
      setNotice("Post saved.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const applyPoster = async () => {
    if (!poster) return;
    setBusy("render");
    setNotice("");
    try {
      const asset = await renderPoster(poster.assetId, {
        headline: poster.headline,
        subtitle: poster.subtitle,
        cta: poster.cta,
        layout: poster.layout,
        ratio: poster.ratio,
      });
      setPoster({ ...poster, assetId: asset.id, version: poster.version + 1 });
      setNotice("Poster updated.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const newImage = async () => {
    const postId = poster?.postId ?? post?.id;
    if (!postId) return;
    const base = poster ?? { ratio, layout, headline: "", subtitle: "", cta: "", version: 0 };
    setBusy("image");
    setNotice("Creating a new image. This can take a minute…");
    try {
      const { task_id } = await generatePoster(postId, {
        aspect_ratio: base.ratio,
        layout: base.layout,
        style,
        headline: base.headline || undefined,
        subtitle: base.subtitle || undefined,
        cta: base.cta || undefined,
        seed: Math.floor(Math.random() * 2_000_000_000),
      });
      const task = await waitForTask(task_id, LONG_TASK_MS);
      if (task.status !== "COMPLETED") {
        throw new Error(task.error || "The image could not be created.");
      }
      const result = (task.result as { agents?: { creative?: { result?: CreativeResult } } })?.agents?.creative?.result;
      if (result?.asset_id) {
        setPoster({ ...posterView(result, base.ratio, base.layout), version: base.version + 1 });
      }
      setNotice("New image created.");
    } catch (err) {
      setNotice("");
      setError(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const changePoster = <K extends keyof PosterView>(key: K, value: PosterView[K]) =>
    setPoster((current) => (current ? { ...current, [key]: value } : current));
  const changePost = <K extends keyof Post>(key: K, value: Post[K]) =>
    setPost((current) => (current ? { ...current, [key]: value } : current));

  const percent = progress ? overallPercent(progress) : 0;
  const sources = research?.sources ?? [];

  return (
    <div className="page create-page">
      <div className="page-header">
        <div>
          <h1>Create</h1>
          <p className="muted">Research a topic, write a LinkedIn post and design a matching poster.</p>
        </div>
      </div>

      <div className="create-grid">
        <div className="create-side">
          <div className="panel card form">
            <h2>Brief</h2>
            {!canRun && <Notice>Your role can view results but not start new work.</Notice>}
            <TextArea
              label="Topic"
              rows={3}
              value={topic}
              onChange={setTopic}
              placeholder="e.g. How mid-size retailers use demand forecasting in 2026"
              disabled={running || !canRun}
            />
            <ListField
              label="Pages to read (optional)"
              value={urls}
              onChange={setUrls}
              hint="Up to 5 web addresses, separated by commas."
              disabled={running || !canRun}
            />
            <label className="check">
              <input type="checkbox" checked={useSite} onChange={(e) => setUseSite(e.target.checked)} disabled={running || !canRun} />
              Also read our company website
            </label>
            {options && (
              <div className="form-row">
                <Select label="Size" value={ratio} onChange={setRatio} options={options.ratios} disabled={running} />
                <Select label="Layout" value={layout} onChange={setLayout} options={options.layouts} disabled={running} />
              </div>
            )}
            {options && <Select label="Image style" value={style} onChange={setStyle} options={options.styles} disabled={running} />}
            <TextField
              label="Poster headline (optional)"
              value={headline}
              onChange={setHeadline}
              hint="Leave empty and AMY writes one."
              maxLength={140}
              disabled={running || !canRun}
            />
            {modelsDown && <Notice kind="error">An AI model is not available right now. See the status below.</Notice>}
            <div className="form-actions">
              <button
                className="btn btn-primary"
                type="button"
                onClick={() => void run()}
                disabled={!canRun || running || topic.trim().length < 2 || modelsDown}
              >
                {running ? "Working…" : "Research & create"}
              </button>
            </div>
          </div>
          <ModelStatusCard compact onStatus={onModels} />
        </div>

        <div className="create-main">
          {error && <Notice kind="error">{error}</Notice>}
          {notice && <Notice kind="success">{notice}</Notice>}

          {progress && (
            <div className="panel card">
              <div className="model-status-head">
                <h2>Progress</h2>
                <span className="muted small">{percent}%</span>
              </div>
              <div className="progress-bar" role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100}>
                <span style={{ width: `${percent}%` }} />
              </div>
              <ol className="steps">
                {progress.steps.map((step) => (
                  <li key={step.agent} className={`step step-${step.state}`}>
                    <span className="step-mark" aria-hidden="true">
                      {step.state === "done" ? "✓" : step.state === "failed" ? "✕" : step.state === "running" ? "●" : "○"}
                    </span>
                    <div>
                      <div>{step.label}</div>
                      {step.detail && <div className="muted small">{step.detail}</div>}
                    </div>
                  </li>
                ))}
              </ol>
              {running && <p className="field-hint">The first run loads the models and can take a few minutes.</p>}
            </div>
          )}

          {poster && (
            <div className="panel card">
              <h2>Poster</h2>
              <div className="poster-layout">
                <figure className="poster-preview">
                  <img
                    key={`${poster.assetId}-${poster.version}`}
                    src={assetUrl(poster.assetId, "png")}
                    alt={`Poster: ${poster.headline}`}
                  />
                </figure>
                <div className="form">
                  <TextField label="Headline" value={poster.headline} onChange={(v) => changePoster("headline", v)} maxLength={140} disabled={!canEdit || !!busy} />
                  <TextField label="Subtitle" value={poster.subtitle} onChange={(v) => changePoster("subtitle", v)} maxLength={220} disabled={!canEdit || !!busy} />
                  <TextField label="Button text" value={poster.cta} onChange={(v) => changePoster("cta", v)} maxLength={40} disabled={!canEdit || !!busy} />
                  {options && (
                    <div className="form-row">
                      <Select label="Size" value={poster.ratio} onChange={(v) => changePoster("ratio", v)} options={options.ratios} disabled={!canEdit || !!busy} />
                      <Select label="Layout" value={poster.layout} onChange={(v) => changePoster("layout", v)} options={options.layouts} disabled={!canEdit || !!busy} />
                    </div>
                  )}
                  {canEdit && (
                    <div className="form-actions wrap">
                      <button className="btn btn-primary" type="button" onClick={() => void applyPoster()} disabled={!!busy}>
                        {busy === "render" ? "Updating…" : "Update poster"}
                      </button>
                      {canRun && (
                        <button className="btn" type="button" onClick={() => void newImage()} disabled={!!busy}>
                          {busy === "image" ? "Creating image…" : "New image"}
                        </button>
                      )}
                    </div>
                  )}
                  <div className="downloads">
                    <span className="field-label">Download</span>
                    {(["png", "jpg", "svg"] as PosterFormat[]).map((fmt) => (
                      <a key={fmt} className="btn btn-small" href={assetUrl(poster.assetId, fmt, true)} download>
                        {fmt.toUpperCase()}
                      </a>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

          {post && (
            <div className="panel card form">
              <div className="model-status-head">
                <h2>Post</h2>
                <Link to="/posts" className="btn btn-small">
                  Open in Posts
                </Link>
              </div>
              <TextField label="Title" value={post.title} onChange={(v) => changePost("title", v)} disabled={!canEdit || !!busy} />
              <TextArea label="Hook" rows={2} value={post.hook} onChange={(v) => changePost("hook", v)} disabled={!canEdit || !!busy} />
              <TextArea label="Caption" rows={8} value={post.body} onChange={(v) => changePost("body", v)} disabled={!canEdit || !!busy} />
              <TextField label="Call to action" value={post.cta} onChange={(v) => changePost("cta", v)} disabled={!canEdit || !!busy} />
              <ListField label="Hashtags" value={post.hashtags} onChange={(v) => changePost("hashtags", v)} disabled={!canEdit || !!busy} />
              {canEdit && (
                <div className="form-actions">
                  <button className="btn btn-primary" type="button" onClick={() => void savePost()} disabled={!!busy}>
                    {busy === "post" ? "Saving…" : "Save post"}
                  </button>
                  {!poster && canRun && (
                    <button className="btn" type="button" onClick={() => void newImage()} disabled={!!busy || modelsDown}>
                      {busy === "image" ? "Creating poster…" : "Create poster"}
                    </button>
                  )}
                </div>
              )}
            </div>
          )}

          {research && (
            <div className="panel card">
              <h2>Research</h2>
              {research.summary && <p>{research.summary}</p>}
              <h3>Sources</h3>
              {sources.length === 0 ? (
                <p className="muted">No web sources were found; the post is based on your company profile only.</p>
              ) : (
                <ol className="sources">
                  {sources.map((source) => (
                    <li key={source.url}>
                      <a href={source.url} target="_blank" rel="noopener noreferrer">
                        {source.title || source.domain}
                      </a>
                      <span className="muted small">
                        {" "}
                        · {source.domain}
                        {source.published_at ? ` · ${source.published_at.slice(0, 10)}` : ""}
                      </span>
                    </li>
                  ))}
                </ol>
              )}
            </div>
          )}

          {!progress && !poster && !post && (
            <div className="panel card empty-state">
              <p className="muted">
                Enter a topic and AMY will search the web, read the best pages, write a post in your brand voice and design a
                poster with your colours and logo. You can edit everything before it goes anywhere.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default CreatePage;
