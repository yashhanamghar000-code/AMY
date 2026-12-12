import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Badge, errorMessage, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import {
  addComment,
  approvalLinkUrl,
  createApprovalLink,
  deleteComment,
  listApprovalLinks,
  listComments,
  resolveComment,
  revokeApprovalLink,
} from "../../services/api/team";
import type { Post } from "../../types/content";
import type { ApprovalLink, PostComment } from "../../types/team";
import { formatDateTime } from "../../utils/time";

/** Review thread on a post: team comments and the client's notes. */
export function CommentsPanel({ postId }: { postId: string }) {
  const { can, user } = useAuth();
  const [items, setItems] = useState<PostComment[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setItems(await listComments(postId));
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [postId]);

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

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!text.trim()) return;
    void act(async () => {
      await addComment(postId, text.trim());
      setText("");
    });
  };

  const open = items.filter((c) => !c.resolved).length;
  return (
    <details className="review-box" open={items.length > 0}>
      <summary>
        Comments {items.length > 0 && <Badge tone={open ? "warn" : "muted"}>{open ? `${open} open` : "all resolved"}</Badge>}
      </summary>
      {error && <Notice kind="error">{error}</Notice>}
      <ul className="comments">
        {items.map((comment) => (
          <li key={comment.id} className={comment.resolved ? "resolved" : ""}>
            <div className="comment-head">
              <strong>{comment.author_name}</strong>
              {comment.source === "client" && <Badge tone="accent">client</Badge>}
              <span className="muted small">{formatDateTime(comment.created_at)}</span>
            </div>
            <p>{comment.text}</p>
            <div className="row-actions">
              {can("edit_posts") && (
                <button
                  className="btn btn-small"
                  type="button"
                  disabled={busy}
                  onClick={() => void act(() => resolveComment(postId, comment.id, !comment.resolved))}
                >
                  {comment.resolved ? "Reopen" : "Resolve"}
                </button>
              )}
              {(comment.author_id === user?.id || can("manage_members")) && (
                <button
                  className="btn btn-small btn-ghost-danger"
                  type="button"
                  disabled={busy}
                  onClick={() => void act(() => deleteComment(postId, comment.id))}
                >
                  Delete
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
      <form className="comment-form" onSubmit={submit}>
        <textarea
          aria-label="New comment"
          placeholder="Write a comment for the team…"
          rows={2}
          maxLength={2000}
          value={text}
          onChange={(e) => setText(e.target.value)}
          disabled={busy}
        />
        <button className="btn" type="submit" disabled={busy || !text.trim()}>
          Comment
        </button>
      </form>
    </details>
  );
}

const DECISION: Record<string, string> = { approve: "approved", changes: "asked for changes" };

function linkState(link: ApprovalLink): string {
  if (link.decision) return `${link.reviewer_name ?? "Client"} ${DECISION[link.decision]} · ${formatDateTime(link.decided_at)}`;
  if (link.revoked) return "Withdrawn";
  if (!link.active) return "Expired";
  return `Open until ${formatDateTime(link.expires_at)}`;
}

/** Send a draft to a client who has no account: one link, one post, one decision. */
export function ClientApprovalPanel({ post, onChanged }: { post: Post; onChanged: () => void }) {
  const [links, setLinks] = useState<ApprovalLink[]>([]);
  const [days, setDays] = useState(7);
  const [fresh, setFresh] = useState("");
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setLinks(await listApprovalLinks(post.id));
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [post.id]);

  useEffect(() => {
    void load();
  }, [load]);

  const create = async () => {
    setBusy(true);
    setError("");
    setCopied(false);
    try {
      const link = await createApprovalLink(post.id, days);
      setFresh(link.path ? approvalLinkUrl(link.path) : "");
      await load();
      onChanged();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(fresh);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  const canSend = ["DRAFT", "REVIEW"].includes(post.status);
  return (
    <details className="review-box" open={links.length > 0}>
      <summary>Client approval link</summary>
      <p className="muted small">
        The client sees only this post (and its poster), and can approve it or ask for changes without an account.
      </p>
      {error && <Notice kind="error">{error}</Notice>}
      {fresh && (
        <div className="link-box">
          <input aria-label="Approval link" readOnly value={fresh} onFocus={(e) => e.target.select()} />
          <button className="btn btn-small" type="button" onClick={() => void copy()}>
            {copied ? "Copied" : "Copy"}
          </button>
          <span className="muted small">Shown once. Send it to your client; it stops working after one decision.</span>
        </div>
      )}
      {canSend ? (
        <div className="inline-form">
          <select aria-label="Link valid for" value={days} onChange={(e) => setDays(Number(e.target.value))} disabled={busy}>
            {[1, 3, 7, 14, 30].map((d) => (
              <option key={d} value={d}>
                valid {d} day{d > 1 ? "s" : ""}
              </option>
            ))}
          </select>
          <button className="btn" type="button" onClick={() => void create()} disabled={busy}>
            {busy ? "Creating…" : "Create client link"}
          </button>
        </div>
      ) : (
        <p className="muted small">Only drafts or posts in review can be sent to a client.</p>
      )}
      {links.length > 0 && (
        <ul className="link-list">
          {links.map((link) => (
            <li key={link.id}>
              <span className="small">{linkState(link)}</span>
              {link.active && (
                <button
                  className="btn btn-small btn-ghost-danger"
                  type="button"
                  disabled={busy}
                  onClick={() => void revokeApprovalLink(post.id, link.id).then(load, (err) => setError(errorMessage(err)))}
                >
                  Withdraw
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </details>
  );
}
