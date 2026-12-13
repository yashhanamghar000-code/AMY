import { useCallback, useEffect, useState } from "react";

import { Link, useRouter } from "../../app/router";
import { errorMessage, ListField, Notice, TextArea, TextField } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { useCommandCenter } from "../../contexts/CommandCenterContext";
import { editPost, getPost } from "../../services/api/content";
import {
  assetUrl,
  composePoster,
  generatePoster,
  getAsset,
  getCreativeOptions,
  renderPoster,
  startCampaign,
} from "../../services/api/creative";
import type { Post } from "../../types/content";
import type {
  AssetDetails,
  ChartItem,
  CreativeOptions,
  CreativeResult,
  ImageQuality,
  ModelStatus,
  PosterBackground,
  PosterFormat,
  PosterTemplate,
  ResearchSummary,
} from "../../types/creative";
import { waitForTask } from "../../utils/waitForTask";
import { applyEvent, overallPercent, startProgress, type CampaignProgress } from "./campaignProgress";
import { readCampaignResult } from "./campaignResult";
import { SourceList } from "../research/ResearchPage";
import { ModelStatusCard } from "./ModelStatusCard";
import { BackgroundPicker, ChartEditor, PictureEdit, TemplateGallery } from "./PosterStudio";

const LONG_TASK_MS = 15 * 60_000; // first run loads both models from disk

interface PosterView {
  /** Empty until the first poster for the post is made. */
  assetId: string;
  postId: string;
  headline: string;
  subtitle: string;
  cta: string;
  layout: string;
  ratio: string;
  template: string;
  badge: string;
  source: string;
  chart: ChartItem[];
  chartUnit: string;
  /** Background of the stored poster (decides whether "Change picture" is offered). */
  background: PosterBackground;
  /** What the AI picture was asked to show. */
  picture: string;
  version: number;
}

const DEFAULT_BACKGROUNDS = [{ id: "ai", label: "AI image" }];

function blankView(postId: string, ratio: string, layout: string): PosterView {
  return {
    assetId: "",
    postId,
    headline: "",
    subtitle: "",
    cta: "",
    layout,
    ratio,
    template: "",
    badge: "",
    source: "",
    chart: [],
    chartUnit: "",
    background: "ai",
    picture: "",
    version: 0,
  };
}

function viewFromAsset(asset: AssetDetails, postId: string, version = 0): PosterView | null {
  const p = asset.poster;
  if (asset.asset_type !== "poster" || !p) return null;
  return {
    assetId: asset.id,
    postId: asset.post_id || postId,
    headline: p.headline ?? "",
    subtitle: p.subtitle ?? "",
    cta: p.cta ?? "",
    layout: p.layout ?? "bottom_band",
    ratio: p.ratio ?? "1:1",
    template: p.template ?? "",
    badge: p.badge ?? "",
    source: p.source ?? "",
    chart: p.chart ?? [],
    chartUnit: p.chart_unit ?? "",
    background: p.background ?? "ai",
    picture: asset.concept ?? "",
    version,
  };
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
    ...blankView(result.post_id, result.aspect_ratio ?? fallbackRatio, result.layout ?? fallbackLayout),
    assetId: result.asset_id,
    headline: result.headline ?? "",
    subtitle: result.subtitle ?? "",
    cta: result.cta ?? "",
  };
}

/** Template-specific text for the API (empty values are left out). */
function templateFields(view: PosterView) {
  const chart = view.chart.filter((row) => row.label.trim());
  return {
    template: view.template || undefined,
    badge: view.badge || undefined,
    source: view.source || undefined,
    chart: view.layout === "chart" ? chart : undefined,
    chart_unit: view.chartUnit || undefined,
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
  const [picture, setPicture] = useState("");

  const [progress, setProgress] = useState<CampaignProgress | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [research, setResearch] = useState<ResearchSummary | null>(null);
  const [post, setPost] = useState<Post | null>(null);
  const [poster, setPoster] = useState<PosterView | null>(null);
  const [busy, setBusy] = useState<"" | "post" | "render" | "image" | "edit">("");
  const [background, setBackground] = useState<PosterBackground>("ai");
  const [quality, setQuality] = useState<ImageQuality>("fast");
  const [photoId, setPhotoId] = useState("");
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
          const view = viewFromAsset(asset, loaded.id);
          if (view) {
            setPoster(view);
            setBackground(view.background);
            if (asset.poster?.style) setStyle(asset.poster.style);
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
        image_brief: picture.trim() || undefined,
      });
      setProgress((current) => (current ? { ...current, taskId: task_id } : startProgress(task_id)));
      const task = await waitForTask(task_id, LONG_TASK_MS);
      const outcome = readCampaignResult(task);
      setResearch(outcome.research);
      if (outcome.postId) {
        setPost(await getPost(outcome.postId));
      }
      if (outcome.poster) {
        const view = posterView(outcome.poster, ratio, layout);
        setPoster(view);
        // Show what the picture was asked to show (the image brief stored with the poster).
        getAsset(view.assetId)
          .then((asset) =>
            setPoster((current) => (current?.assetId === view.assetId ? { ...current, picture: asset.concept ?? "" } : current))
          )
          .catch(() => undefined);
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
        ...templateFields(poster),
      });
      setPoster({ ...poster, assetId: asset.id, version: poster.version + 1 });
      setNotice("Poster updated.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const showPoster = async (assetId: string, postId: string, version: number) => {
    const view = viewFromAsset(await getAsset(assetId), postId, version);
    if (view) setPoster(view);
  };

  /** A new poster: AI image (task on the GPU) or brand colours / own photo (instant). */
  const makePoster = async () => {
    const postId = poster?.postId ?? post?.id;
    if (!postId) return;
    const base = poster ?? blankView(postId, ratio, layout);
    const settings = {
      aspect_ratio: base.ratio,
      layout: base.layout,
      style,
      headline: base.headline || undefined,
      subtitle: base.subtitle || undefined,
      cta: base.cta || undefined,
      ...templateFields(base),
    };
    setBusy("image");
    setNotice(background === "ai" ? "Creating a new image. This can take a minute…" : "");
    try {
      if (background === "ai") {
        const { task_id } = await generatePoster(postId, {
          ...settings,
          background: "ai",
          quality,
          image_brief: picture.trim() || undefined,
          seed: Math.floor(Math.random() * 2_000_000_000),
        });
        const task = await waitForTask(task_id, LONG_TASK_MS);
        if (task.status !== "COMPLETED") {
          throw new Error(task.error || "The image could not be created.");
        }
        const result = (task.result as { agents?: { creative?: { result?: CreativeResult } } })?.agents?.creative
          ?.result;
        if (result?.asset_id) await showPoster(result.asset_id, postId, base.version + 1);
        setNotice("New image created.");
      } else {
        const asset = await composePoster(postId, {
          ...settings,
          background,
          background_asset_id: background === "photo" ? photoId : undefined,
        });
        await showPoster(asset.id, postId, base.version + 1);
        setNotice("Poster created.");
      }
    } catch (err) {
      setNotice("");
      setError(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const chooseTemplate = (template: PosterTemplate | null) => {
    setPoster((current) => {
      const base = current ?? blankView(post?.id ?? "", ratio, layout);
      if (!template) return { ...base, template: "" };
      // Fields the new template does not use are cleared (e.g. a source line on an event poster).
      const usesBadge = template.fields.badge !== undefined || !!template.badge;
      const chart = template.layout === "chart";
      return {
        ...base,
        template: template.id,
        layout: template.layout,
        badge: usesBadge ? base.badge || template.badge : "",
        source: template.fields.source !== undefined ? base.source : "",
        chart: chart ? base.chart : [],
        chartUnit: chart ? base.chartUnit || "%" : "",
      };
    });
    if (template) {
      setStyle(template.style);
      setBackground(template.background);
    }
  };

  const changePoster = <K extends keyof PosterView>(key: K, value: PosterView[K]) =>
    setPoster((current) => {
      const base = current ?? (post ? blankView(post.id, ratio, layout) : null);
      return base ? { ...base, [key]: value } : current;
    });
  const changePost = <K extends keyof Post>(key: K, value: Post[K]) =>
    setPost((current) => (current ? { ...current, [key]: value } : current));

  const percent = progress ? overallPercent(progress) : 0;
  const draft = poster ?? (post ? blankView(post.id, ratio, layout) : null);
  const template = options?.templates?.find((t) => t.id === draft?.template);
  const hint = (field: "headline" | "subtitle" | "cta" | "badge" | "source", fallback: string) =>
    template?.fields[field] ?? fallback;
  const canMake = background === "ai" ? canRun : canEdit;
  const photoMissing = background === "photo" && !photoId;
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
            <TextArea
              label="Describe the picture (optional)"
              rows={2}
              value={picture}
              onChange={setPicture}
              placeholder="e.g. factory chimneys with CO2 clouds next to a green forest"
              hint="Used for AI images. Leave empty and AMY draws your topic."
              maxLength={600}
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

          {draft && (
            <div className="panel card">
              <h2>Poster</h2>
              <div className="poster-layout">
                <figure className="poster-preview">
                  {draft.assetId ? (
                    <img
                      key={`${draft.assetId}-${draft.version}`}
                      src={assetUrl(draft.assetId, "png")}
                      alt={`Poster: ${draft.headline}`}
                    />
                  ) : (
                    <div className="poster-empty muted">No poster yet. Pick a template and background, then “Make poster”.</div>
                  )}
                  {draft.assetId && draft.background === "ai" && draft.picture && (
                    <figcaption className="field-hint">
                      Picture asked for: {draft.picture}. Not right? Write your own in “Describe the picture” and
                      click “Make new poster”.
                    </figcaption>
                  )}
                </figure>
                <div className="form">
                  {options?.templates && (
                    <TemplateGallery
                      templates={options.templates}
                      value={draft.template}
                      onChange={chooseTemplate}
                      disabled={!canEdit || !!busy}
                    />
                  )}
                  {template && <p className="field-hint">{template.description}</p>}
                  <TextField label={hint("headline", "Headline")} value={draft.headline} onChange={(v) => changePoster("headline", v)} maxLength={140} disabled={!canEdit || !!busy} />
                  <TextField label={hint("subtitle", "Subtitle")} value={draft.subtitle} onChange={(v) => changePoster("subtitle", v)} maxLength={220} disabled={!canEdit || !!busy} />
                  <TextField label={hint("cta", "Button text")} value={draft.cta} onChange={(v) => changePoster("cta", v)} maxLength={40} disabled={!canEdit || !!busy} />
                  {(template?.fields.badge !== undefined || draft.badge) && (
                    <TextField label={hint("badge", "Badge")} value={draft.badge} onChange={(v) => changePoster("badge", v)} maxLength={40} disabled={!canEdit || !!busy} />
                  )}
                  {(template?.fields.source !== undefined || draft.source) && (
                    <TextField
                      label={hint("source", "Source")}
                      value={draft.source}
                      onChange={(v) => changePoster("source", v)}
                      maxLength={120}
                      hint="Shown on the poster. Leave empty for your own numbers (“your data”)."
                      disabled={!canEdit || !!busy}
                    />
                  )}
                  {(draft.layout === "chart" || draft.layout === "stat") && (
                    <ChartEditor
                      rows={draft.chart}
                      unit={draft.chartUnit}
                      postId={draft.postId}
                      onRows={(rows) => changePoster("chart", rows)}
                      onUnit={(unit) => changePoster("chartUnit", unit)}
                      onUseFigure={
                        draft.layout === "stat"
                          ? (figure) => {
                              changePoster("headline", figure.value);
                              changePoster("source", figure.domain);
                            }
                          : undefined
                      }
                      disabled={!canEdit || !!busy}
                    />
                  )}
                  {options && (
                    <div className="form-row">
                      <Select label="Size" value={draft.ratio} onChange={(v) => changePoster("ratio", v)} options={options.ratios} disabled={!canEdit || !!busy} />
                      <Select label="Layout" value={draft.layout} onChange={(v) => changePoster("layout", v)} options={options.layouts} disabled={!canEdit || !!busy} />
                    </div>
                  )}
                  {canEdit && draft.assetId && (
                    <div className="form-actions wrap">
                      <button className="btn btn-primary" type="button" onClick={() => void applyPoster()} disabled={!!busy}>
                        {busy === "render" ? "Updating…" : "Update poster"}
                      </button>
                    </div>
                  )}
                  {(canEdit || canRun) && (
                    <div className="poster-make">
                      <BackgroundPicker
                        backgrounds={options?.backgrounds ?? DEFAULT_BACKGROUNDS}
                        qualities={options?.qualities ?? []}
                        value={background}
                        quality={quality}
                        photoId={photoId}
                        postId={draft.postId}
                        onChange={setBackground}
                        onQuality={setQuality}
                        onPhoto={setPhotoId}
                        disabled={!canEdit || !!busy}
                      />
                      <div className="form-actions wrap">
                        <button
                          className="btn"
                          type="button"
                          onClick={() => void makePoster()}
                          disabled={!canMake || !!busy || photoMissing || (background === "ai" && modelsDown)}
                        >
                          {busy === "image" ? "Making poster…" : draft.assetId ? "Make new poster" : "Make poster"}
                        </button>
                      </div>
                    </div>
                  )}
                  {canRun && draft.assetId && draft.background !== "brand" && (
                    <PictureEdit
                      assetId={draft.assetId}
                      disabled={!!busy && busy !== "edit"}
                      onBusy={(working) => setBusy(working ? "edit" : "")}
                      onDone={(assetId) => void showPoster(assetId, draft.postId, draft.version + 1)}
                    />
                  )}
                  {draft.assetId && (
                    <div className="downloads">
                      <span className="field-label">Download</span>
                      {(["png", "jpg", "svg"] as PosterFormat[]).map((fmt) => (
                        <a key={fmt} className="btn btn-small" href={assetUrl(draft.assetId, fmt, true)} download>
                          {fmt.toUpperCase()}
                        </a>
                      ))}
                    </div>
                  )}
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
                <SourceList sources={sources} />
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
