import { useState, type FormEvent } from "react";

import { errorMessage, Notice, TextArea, TextField } from "../../components/ui/Form";
import { repurposeArticle } from "../../services/api/content";
import type { Post } from "../../types/content";

/** Turn a blog post / article (web address or pasted text) into several draft posts. */
export function RepurposePanel({ onCreated, onClose }: { onCreated: (posts: Post[]) => void; onClose: () => void }) {
  const [url, setUrl] = useState("");
  const [text, setText] = useState("");
  const [count, setCount] = useState(3);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const ready = url.trim().length > 3 || text.trim().length >= 200;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const posts = await repurposeArticle({
        ...(text.trim() ? { text: text.trim() } : { url: url.trim() }),
        count,
      });
      onCreated(posts);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="panel card form repurpose" onSubmit={submit}>
      <div className="model-status-head">
        <h2>Repurpose an article</h2>
        <button className="btn btn-small" type="button" onClick={onClose} disabled={busy}>
          Close
        </button>
      </div>
      <p className="muted small">
        AMY reads the article and writes several draft posts with different angles, crediting the source. Nothing is
        published.
      </p>
      {error && <Notice kind="error">{error}</Notice>}
      <TextField label="Web address" value={url} onChange={setUrl} placeholder="https://…" disabled={busy || !!text.trim()} />
      <TextArea
        label="…or paste the article text"
        rows={4}
        value={text}
        onChange={setText}
        hint="At least 200 characters. Pasted text is used instead of the web address."
        disabled={busy}
      />
      <label className="field">
        <span className="field-label">Number of posts</span>
        <select value={count} onChange={(e) => setCount(Number(e.target.value))} disabled={busy}>
          {[1, 2, 3, 4, 5].map((n) => (
            <option key={n} value={n}>
              {n}
            </option>
          ))}
        </select>
      </label>
      <div className="form-actions">
        <button className="btn btn-primary" type="submit" disabled={busy || !ready}>
          {busy ? "Reading and writing…" : "Create drafts"}
        </button>
      </div>
    </form>
  );
}
