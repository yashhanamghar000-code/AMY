import { useState } from "react";

import { errorMessage, Notice, TextField } from "../../components/ui/Form";
import { recordMetrics } from "../../services/api/planning";
import type { Post } from "../../types/content";
import { formatDateTime } from "../../utils/time";

const FIELDS = [
  ["reactions", "Reactions"],
  ["comments", "Comments"],
  ["reposts", "Reposts"],
  ["impressions", "Impressions (optional)"],
] as const;

type Key = (typeof FIELDS)[number][0];

/** Results of a published post, typed in from LinkedIn. Used for "When to post". */
export function PostResults({ post, onSaved }: { post: Post; onSaved: () => void }) {
  const current = post.metrics;
  const [values, setValues] = useState<Record<Key, string>>({
    reactions: String(current?.reactions ?? ""),
    comments: String(current?.comments ?? ""),
    reposts: String(current?.reposts ?? ""),
    impressions: current?.impressions != null ? String(current.impressions) : "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  const number = (key: Key) => Math.max(0, Math.floor(Number(values[key]) || 0));

  const save = async () => {
    setBusy(true);
    setError("");
    setSaved(false);
    try {
      await recordMetrics(post.id, {
        reactions: number("reactions"),
        comments: number("comments"),
        reposts: number("reposts"),
        ...(values.impressions.trim() ? { impressions: number("impressions") } : {}),
      });
      setSaved(true);
      onSaved();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="post-results">
      <span className="field-label">Results from LinkedIn</span>
      <p className="field-hint">
        Copy the numbers from the post on LinkedIn. AMY uses them to suggest when to post; it does not read them
        from LinkedIn.
        {current?.recorded_at ? ` Last updated ${formatDateTime(new Date(current.recorded_at * 1000).toISOString())}.` : ""}
      </p>
      <div className="results-grid">
        {FIELDS.map(([key, label]) => (
          <TextField
            key={key}
            label={label}
            type="number"
            value={values[key]}
            onChange={(v) => setValues((all) => ({ ...all, [key]: v }))}
            disabled={busy}
          />
        ))}
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      {saved && <Notice kind="success">Results saved.</Notice>}
      <button className="btn btn-small" type="button" onClick={() => void save()} disabled={busy}>
        {busy ? "Saving…" : "Save results"}
      </button>
    </div>
  );
}
