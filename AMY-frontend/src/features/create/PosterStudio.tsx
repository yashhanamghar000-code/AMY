import { useRef, useState } from "react";

import { errorMessage, Notice, TextField } from "../../components/ui/Form";
import {
  editPosterPicture,
  getResearchFigures,
  templatePreviewUrl,
  uploadPhoto,
} from "../../services/api/creative";
import type {
  ChartItem,
  Choice,
  CreativeResult,
  ImageQuality,
  PosterBackground,
  PosterTemplate,
  ResearchFigure,
} from "../../types/creative";
import { waitForTask } from "../../utils/waitForTask";

const LONG_TASK_MS = 15 * 60_000;
export const MAX_CHART_ROWS = 6;

/** Ready-made designs, each shown as a small preview in the workspace's colours. */
export function TemplateGallery({
  templates,
  value,
  onChange,
  disabled,
}: {
  templates: PosterTemplate[];
  value: string;
  onChange: (template: PosterTemplate | null) => void;
  disabled?: boolean;
}) {
  if (templates.length === 0) return null;
  return (
    <div className="field">
      <span className="field-label">Template</span>
      <div className="template-gallery" role="radiogroup" aria-label="Poster template">
        <button
          type="button"
          role="radio"
          aria-checked={!value}
          className={`template-tile template-none${!value ? " selected" : ""}`}
          onClick={() => onChange(null)}
          disabled={disabled}
        >
          <span className="template-free">Aa</span>
          <span className="template-label">Free layout</span>
        </button>
        {templates.map((t) => (
          <button
            key={t.id}
            type="button"
            role="radio"
            aria-checked={value === t.id}
            className={`template-tile${value === t.id ? " selected" : ""}`}
            onClick={() => onChange(t)}
            disabled={disabled}
            title={t.description}
          >
            <img src={templatePreviewUrl(t.id)} alt="" loading="lazy" />
            <span className="template-label">{t.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function shortLabel(figure: ResearchFigure): string {
  return (figure.domain || figure.title || "Source").slice(0, 40);
}

/** Up to 6 bars; numbers can come from the research (only figures found word for word). */
export function ChartEditor({
  rows,
  unit,
  postId,
  onRows,
  onUnit,
  onUseFigure,
  disabled,
}: {
  rows: ChartItem[];
  unit: string;
  postId: string;
  onRows: (rows: ChartItem[]) => void;
  onUnit: (unit: string) => void;
  /** For key-number posters: put the figure in the headline. Omit for charts. */
  onUseFigure?: (figure: ResearchFigure) => void;
  disabled?: boolean;
}) {
  const [figures, setFigures] = useState<ResearchFigure[] | null>(null);
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const chart = !onUseFigure;

  const find = async () => {
    setLoading(true);
    setError("");
    try {
      const result = await getResearchFigures(postId || undefined);
      setFigures(result.figures);
      setNote(result.note);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const setRow = (index: number, change: Partial<ChartItem>) =>
    onRows(rows.map((row, i) => (i === index ? { ...row, ...change } : row)));

  return (
    <div className="chart-editor">
      {chart && (
        <>
          <span className="field-label">Chart bars (max {MAX_CHART_ROWS})</span>
          {rows.map((row, i) => (
            <div className="chart-row" key={i}>
              <input
                aria-label={`Bar ${i + 1} label`}
                value={row.label}
                maxLength={40}
                onChange={(e) => setRow(i, { label: e.target.value })}
                disabled={disabled}
              />
              <input
                aria-label={`Bar ${i + 1} value`}
                type="number"
                min={0}
                value={Number.isFinite(row.value) ? row.value : 0}
                onChange={(e) => setRow(i, { value: Math.max(0, Number(e.target.value) || 0) })}
                disabled={disabled}
              />
              <button
                type="button"
                className="btn btn-small"
                aria-label={`Remove bar ${i + 1}`}
                onClick={() => onRows(rows.filter((_, j) => j !== i))}
                disabled={disabled}
              >
                ✕
              </button>
            </div>
          ))}
          <div className="form-row">
            <button
              type="button"
              className="btn btn-small"
              onClick={() => onRows([...rows, { label: "", value: 0 }])}
              disabled={disabled || rows.length >= MAX_CHART_ROWS}
            >
              Add bar
            </button>
            <TextField label="Unit" value={unit} onChange={onUnit} maxLength={12} placeholder="%" disabled={disabled} />
          </div>
        </>
      )}
      <button type="button" className="btn btn-small" onClick={() => void find()} disabled={disabled || loading}>
        {loading ? "Looking…" : "Find numbers in research"}
      </button>
      {error && <Notice kind="error">{error}</Notice>}
      {figures && (
        <div className="figures">
          <p className="field-hint">{note}</p>
          {figures.length === 0 ? (
            <p className="muted small">No numbers found. Type your own; the poster then says “Source: your data”.</p>
          ) : (
            <ul>
              {figures.map((f, i) => (
                <li key={`${f.url}-${i}`}>
                  <strong>{f.value}</strong> <span className="muted small">“{f.sentence.slice(0, 160)}”</span>{" "}
                  <a href={f.url} target="_blank" rel="noopener noreferrer" className="small">
                    {f.domain}
                  </a>{" "}
                  <button
                    type="button"
                    className="btn btn-small"
                    disabled={disabled || (chart && rows.length >= MAX_CHART_ROWS)}
                    onClick={() =>
                      onUseFigure
                        ? onUseFigure(f)
                        : onRows([...rows, { label: shortLabel(f), value: f.number }])
                    }
                  >
                    {chart ? "Add to chart" : "Use"}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

/** AI image, brand colours (instant) or the user's own photo. */
export function BackgroundPicker({
  backgrounds,
  qualities,
  value,
  quality,
  photoId,
  postId,
  onChange,
  onQuality,
  onPhoto,
  disabled,
}: {
  backgrounds: Choice[];
  qualities: Choice[];
  value: PosterBackground;
  quality: ImageQuality;
  photoId: string;
  postId: string;
  onChange: (value: PosterBackground) => void;
  onQuality: (value: ImageQuality) => void;
  onPhoto: (assetId: string) => void;
  disabled?: boolean;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  const upload = async (file: File | undefined) => {
    if (!file) return;
    setUploading(true);
    setError("");
    try {
      const asset = await uploadPhoto(file, postId || undefined);
      onPhoto(asset.id);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setUploading(false);
      if (input.current) input.current.value = "";
    }
  };

  return (
    <div className="field">
      <span className="field-label">Background</span>
      <div className="segmented" role="radiogroup" aria-label="Background">
        {backgrounds.map((b) => (
          <label key={b.id} className={`segment${value === b.id ? " selected" : ""}`}>
            <input
              type="radio"
              name="poster-background"
              value={b.id}
              checked={value === b.id}
              onChange={() => onChange(b.id as PosterBackground)}
              disabled={disabled}
            />
            {b.label}
          </label>
        ))}
      </div>
      {value === "ai" && qualities.length > 1 && (
        <label className="field">
          <span className="field-label">Image quality</span>
          <select value={quality} onChange={(e) => onQuality(e.target.value as ImageQuality)} disabled={disabled}>
            {qualities.map((q) => (
              <option key={q.id} value={q.id}>
                {q.label}
              </option>
            ))}
          </select>
          {quality === "high" && (
            <span className="field-hint">Slower and needs the extra quality model installed on the AI computer.</span>
          )}
        </label>
      )}
      {value === "photo" && (
        <div className="photo-upload">
          {photoId ? (
            <span className="badge badge-ok">Photo ready</span>
          ) : (
            <span className="muted small">JPG, PNG or WebP, up to 8 MB.</span>
          )}
          <input
            ref={input}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            aria-label="Upload a photo"
            className="sr-only"
            onChange={(e) => void upload(e.target.files?.[0])}
          />
          <button type="button" className="btn btn-small" onClick={() => input.current?.click()} disabled={disabled || uploading}>
            {uploading ? "Uploading…" : photoId ? "Choose another photo" : "Upload photo"}
          </button>
        </div>
      )}
      {error && <Notice kind="error">{error}</Notice>}
    </div>
  );
}

/** "Change the picture" with words: image-to-image on the current background. */
export function PictureEdit({
  assetId,
  onDone,
  onBusy,
  disabled,
}: {
  assetId: string;
  onDone: (assetId: string) => void;
  onBusy: (busy: boolean) => void;
  disabled?: boolean;
}) {
  const [instruction, setInstruction] = useState("");
  const [strength, setStrength] = useState(0.55);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");

  const run = async () => {
    setWorking(true);
    onBusy(true);
    setError("");
    try {
      const { task_id } = await editPosterPicture(assetId, instruction.trim(), strength);
      const task = await waitForTask(task_id, LONG_TASK_MS);
      if (task.status !== "COMPLETED") throw new Error(task.error || "The picture could not be changed.");
      const result = (task.result as { agents?: { creative?: { result?: CreativeResult } } })?.agents?.creative?.result;
      if (result?.asset_id) {
        setInstruction("");
        onDone(result.asset_id);
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setWorking(false);
      onBusy(false);
    }
  };

  return (
    <div className="picture-edit">
      <TextField
        label="Change the picture"
        value={instruction}
        onChange={setInstruction}
        placeholder="e.g. make it an evening scene"
        maxLength={300}
        disabled={disabled || working}
      />
      <label className="field">
        <span className="field-label">How much to change: {strength < 0.45 ? "a little" : strength < 0.65 ? "medium" : "a lot"}</span>
        <input
          type="range"
          min={0.3}
          max={0.8}
          step={0.05}
          value={strength}
          onChange={(e) => setStrength(Number(e.target.value))}
          disabled={disabled || working}
        />
      </label>
      <p className="field-hint">
        AMY repaints the whole picture a little; it cannot change only one area. The texts, logo and colours stay.
      </p>
      {error && <Notice kind="error">{error}</Notice>}
      <button
        type="button"
        className="btn"
        onClick={() => void run()}
        disabled={disabled || working || instruction.trim().length < 3}
      >
        {working ? "Changing the picture…" : "Change picture"}
      </button>
    </div>
  );
}
