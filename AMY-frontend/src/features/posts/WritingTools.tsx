import { useEffect, useState } from "react";

import { errorMessage, Notice } from "../../components/ui/Form";
import { assetUrl } from "../../services/api/creative";
import {
  createCarousel,
  getHooks,
  getVariations,
  getWritingOptions,
  rewriteTone,
  scoreHashtags,
} from "../../services/api/content";
import type {
  CarouselAsset,
  DraftText,
  HashtagReport,
  HookIdea,
  Post,
  Tone,
  Variation,
  WritingOptions,
} from "../../types/content";

type Result =
  | { kind: "tone"; draft: DraftText & { tone: Tone } }
  | { kind: "variations"; items: Variation[] }
  | { kind: "hooks"; items: HookIdea[] }
  | { kind: "hashtags"; report: HashtagReport }
  | { kind: "carousel"; asset: CarouselAsset };

export type DraftPatch = Partial<{ hook: string; body: string; cta: string; hashtags: string[] }>;

const VERDICT_TONE: Record<string, string> = { keep: "ok", consider: "warn", replace: "danger" };

/**
 * Suggestions for one post: tone rewrite, 3 variations, hook ideas, hashtag
 * scores and a carousel PDF. Text suggestions are only applied to the editor
 * (the user still saves); nothing is overwritten on the server.
 */
export function WritingTools({
  post,
  hashtags,
  canApply,
  canRun,
  onApply,
  onCarousel,
}: {
  post: Post;
  /** Current hashtags in the editor (may be unsaved). */
  hashtags: string[];
  canApply: boolean;
  canRun: boolean;
  onApply: (patch: DraftPatch, label: string) => void;
  onCarousel: () => void;
}) {
  const [options, setOptions] = useState<WritingOptions | null>(null);
  const [tone, setTone] = useState<Tone>("friendly");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [result, setResult] = useState<Result | null>(null);

  useEffect(() => {
    getWritingOptions()
      .then(setOptions)
      .catch(() => setOptions(null));
  }, []);

  const go = async (label: string, action: () => Promise<Result>) => {
    setBusy(label);
    setError("");
    try {
      setResult(await action());
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const disabled = !!busy;
  const apply = (patch: DraftPatch, label: string) => {
    onApply(patch, label);
    setResult(null);
  };

  return (
    <section className="writing-tools" aria-label="Writing tools">
      <div className="writing-tools-bar">
        <span className="field-label">Writing tools</span>
        {canRun && (
          <>
            <label className="inline-select">
              <span className="sr-only">Tone</span>
              <select value={tone} onChange={(e) => setTone(e.target.value as Tone)} disabled={disabled}>
                {(options?.tones ?? []).map((t) => (
                  <option key={t.id} value={t.id} title={t.description}>
                    {t.label}
                  </option>
                ))}
              </select>
            </label>
            <button
              className="btn btn-small"
              type="button"
              disabled={disabled}
              onClick={() => void go("tone", async () => ({ kind: "tone", draft: await rewriteTone(post.id, tone) }))}
            >
              {busy === "tone" ? "Rewriting…" : "Rewrite in tone"}
            </button>
            <button
              className="btn btn-small"
              type="button"
              disabled={disabled}
              onClick={() =>
                void go("variations", async () => ({ kind: "variations", items: await getVariations(post.id, tone) }))
              }
            >
              {busy === "variations" ? "Writing…" : "3 variations"}
            </button>
            <button
              className="btn btn-small"
              type="button"
              disabled={disabled}
              onClick={() => void go("hooks", async () => ({ kind: "hooks", items: await getHooks(post.id) }))}
            >
              {busy === "hooks" ? "Thinking…" : "Hook ideas"}
            </button>
          </>
        )}
        <button
          className="btn btn-small"
          type="button"
          disabled={disabled}
          onClick={() =>
            void go("hashtags", async () => ({ kind: "hashtags", report: await scoreHashtags(post.id, hashtags) }))
          }
        >
          {busy === "hashtags" ? "Scoring…" : "Score hashtags"}
        </button>
        {canRun && (
          <button
            className="btn btn-small"
            type="button"
            disabled={disabled}
            onClick={() =>
              void go("carousel", async () => {
                const asset = await createCarousel(post.id);
                onCarousel();
                return { kind: "carousel", asset };
              })
            }
          >
            {busy === "carousel" ? "Designing…" : "Carousel PDF"}
          </button>
        )}
      </div>
      {busy && busy !== "hashtags" && <p className="field-hint">The local model can take up to a minute.</p>}
      {error && <Notice kind="error">{error}</Notice>}

      {result?.kind === "tone" && (
        <div className="suggestion">
          <div className="suggestion-head">
            <strong>{result.draft.tone} tone</strong>
            {canApply && (
              <button className="btn btn-small btn-primary" type="button" onClick={() => apply(result.draft, "Tone applied")}>
                Use this
              </button>
            )}
          </div>
          <p className="suggestion-hook">{result.draft.hook}</p>
          <p className="suggestion-body">{result.draft.body}</p>
        </div>
      )}

      {result?.kind === "variations" && (
        <div className="suggestion-grid">
          {result.items.map((v) => (
            <div key={v.style} className="suggestion">
              <div className="suggestion-head">
                <strong>{v.label}</strong>
                {canApply && (
                  <button className="btn btn-small btn-primary" type="button" onClick={() => apply(v, `${v.label} version applied`)}>
                    Use this
                  </button>
                )}
              </div>
              <p className="suggestion-hook">{v.hook}</p>
              <p className="suggestion-body">{v.body}</p>
            </div>
          ))}
        </div>
      )}

      {result?.kind === "hooks" && (
        <ul className="suggestion-list">
          {result.items.map((h) => (
            <li key={h.text}>
              <span className="badge">{h.style}</span>
              <span>{h.text}</span>
              {canApply && (
                <button className="btn btn-small" type="button" onClick={() => apply({ hook: h.text }, "Hook applied")}>
                  Use
                </button>
              )}
            </li>
          ))}
        </ul>
      )}

      {result?.kind === "hashtags" && (
        <div className="suggestion">
          <ul className="hashtag-scores">
            {result.report.scores.map((s) => (
              <li key={s.tag}>
                <span className={`badge badge-${VERDICT_TONE[s.verdict]}`}>{s.score}</span>
                <strong>{s.tag}</strong>
                <span className="muted small">{s.reasons.join(" ")}</span>
              </li>
            ))}
          </ul>
          {result.report.advice.map((a) => (
            <p key={a} className="small">
              {a}
            </p>
          ))}
          {result.report.suggestions.length > 0 && (
            <div className="suggestion-head">
              <span className="small">Ideas: {result.report.suggestions.join(" ")}</span>
              {canApply && (
                <button
                  className="btn btn-small"
                  type="button"
                  onClick={() =>
                    apply(
                      {
                        hashtags: [
                          ...result.report.scores.filter((s) => s.verdict !== "replace").map((s) => s.tag),
                          ...result.report.suggestions,
                        ].slice(0, 5),
                      },
                      "Hashtags updated"
                    )
                  }
                >
                  Keep good ones + add ideas
                </button>
              )}
            </div>
          )}
          <p className="field-hint">{result.report.basis}</p>
        </div>
      )}

      {result?.kind === "carousel" && (
        <div className="suggestion carousel-result">
          <div className="carousel-pages">
            {Array.from({ length: result.asset.pages }, (_, i) => (
              <img
                key={i}
                src={assetUrl(result.asset.id, undefined, false, i + 1)}
                alt={`Slide ${i + 1}: ${result.asset.slides[i]?.title ?? ""}`}
              />
            ))}
          </div>
          <a className="btn btn-small btn-primary" href={assetUrl(result.asset.id, "pdf", true)} download>
            Download PDF ({result.asset.pages} pages)
          </a>
          <p className="field-hint">Upload the PDF to LinkedIn as a document post.</p>
        </div>
      )}
    </section>
  );
}
