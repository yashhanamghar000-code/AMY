import { useEffect, useState, type FormEvent } from "react";

import { errorMessage, Loading, Notice } from "../../components/ui/Form";
import { clientPosterUrl, getClientApproval, sendClientDecision } from "../../services/api/team";
import type { ClientApprovalView } from "../../types/team";
import { formatDateTime } from "../../utils/time";

const NAME_KEY = "amy.client-name";

function storedName(): string {
  try {
    return window.localStorage.getItem(NAME_KEY) ?? "";
  } catch {
    return "";
  }
}

/** Public page for a client: read one post, approve it or ask for changes. No account needed. */
export function ClientApprovalPage({ token }: { token: string }) {
  const [view, setView] = useState<ClientApprovalView | null>(null);
  const [name, setName] = useState(storedName);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState<"" | "approve" | "changes">("");
  const [error, setError] = useState("");

  useEffect(() => {
    getClientApproval(token).then(setView).catch((err) => setError(errorMessage(err)));
  }, [token]);

  const decide = async (decision: "approve" | "changes", event?: FormEvent) => {
    event?.preventDefault();
    if (!name.trim()) {
      setError("Please enter your name first.");
      return;
    }
    if (decision === "changes" && !comment.trim()) {
      setError("Tell the team what to change.");
      return;
    }
    setBusy(decision);
    setError("");
    try {
      try {
        window.localStorage.setItem(NAME_KEY, name.trim());
      } catch {
        // ignore
      }
      setView(await sendClientDecision(token, { decision, name: name.trim(), comment: comment.trim() }));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  if (!view && !error) return <Loading label="Opening the post…" />;

  return (
    <main className="client-approval">
      <header className="ca-head">
        <span className="tn-mark">A</span>
        <div>
          <strong>{view?.company || "Post review"}</strong>
          <span className="muted small">Post for review</span>
        </div>
      </header>
      {error && <Notice kind="error">{error}</Notice>}
      {view && (
        <>
          <article className="ca-post panel card">
            {view.has_poster && <img src={clientPosterUrl(token)} alt="Poster for this post" />}
            <p className="ca-hook">{view.post.hook}</p>
            <p className="ca-body">{view.post.body}</p>
            {view.post.cta && <p className="ca-body">{view.post.cta}</p>}
            {view.post.hashtags?.length > 0 && <p className="ca-tags">{view.post.hashtags.join(" ")}</p>}
          </article>

          {view.decision ? (
            <Notice kind="success">
              {view.reviewer_name ?? "You"} {view.decision === "approve" ? "approved this post" : "asked for changes"}
              {view.decided_at ? ` on ${formatDateTime(view.decided_at)}` : ""}. Thank you, the team has been told.
            </Notice>
          ) : view.can_decide ? (
            <form className="ca-form panel card" onSubmit={(e) => void decide("approve", e)}>
              <label className="field">
                <span className="field-label">Your name</span>
                <input value={name} onChange={(e) => setName(e.target.value)} maxLength={80} autoComplete="name" required />
              </label>
              <label className="field">
                <span className="field-label">Comment (needed when you ask for changes)</span>
                <textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={2000} />
              </label>
              <div className="ca-actions">
                <button className="btn btn-ok" type="submit" disabled={!!busy}>
                  {busy === "approve" ? "Approving…" : "Approve"}
                </button>
                <button className="btn btn-danger" type="button" disabled={!!busy} onClick={() => void decide("changes")}>
                  {busy === "changes" ? "Sending…" : "Ask for changes"}
                </button>
              </div>
              <p className="muted small">Link valid until {formatDateTime(view.expires_at)}. It works once.</p>
            </form>
          ) : (
            <Notice>This post can no longer be reviewed with this link (status: {view.status.toLowerCase()}).</Notice>
          )}
        </>
      )}
    </main>
  );
}
