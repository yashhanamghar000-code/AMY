import { useState } from "react";

import { Link } from "../../app/router";

import { Badge, cleanList, errorMessage, ListField, Notice, TextArea, TextField } from "../../components/ui/Form";
import { env } from "../../config/env";
import { useAuth } from "../../contexts/AuthContext";
import { getApiWorkspace } from "../../services/api/client";
import {
  approvePost,
  createImage,
  deletePost,
  editPost,
  publishPost,
  rejectPost,
  schedulePost,
  submitForReview,
} from "../../services/api/content";
import type { Post } from "../../types/content";
import { formatDateTime, toLocalInputValue } from "../../utils/time";
import { waitForTask } from "../../utils/waitForTask";
import { STATUS_TONE, statusLabel } from "./PostsPage";
import { PostResults } from "./PostResults";
import { OtherNetworks } from "./OtherNetworks";
import { ClientApprovalPanel, CommentsPanel } from "./ReviewPanels";
import { WritingTools, type DraftPatch } from "./WritingTools";

const EDITABLE = new Set(["DRAFT", "REVIEW", "APPROVED"]);

export function imageUrl(assetId: string): string {
  const workspace = getApiWorkspace();
  return `${env.apiBaseUrl}/assets/${encodeURIComponent(assetId)}/file${workspace ? `?workspace=${encodeURIComponent(workspace)}` : ""}`;
}

export function PostEditor({
  post,
  onChanged,
  onDeleted,
}: {
  post: Post;
  onChanged: () => Promise<void> | void;
  onDeleted: () => void;
}) {
  const { can } = useAuth();
  const [draft, setDraft] = useState({
    title: post.title ?? "",
    hook: post.hook ?? "",
    body: post.body ?? "",
    cta: post.cta ?? "",
    hashtags: post.hashtags ?? [],
  });
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  // Planned posts (calendar autopilot) default to their planned time when it is still ahead.
  const [scheduleAt, setScheduleAt] = useState(() => {
    const planned = post.planned_at ? new Date(post.planned_at) : null;
    const when = planned && planned.getTime() > Date.now() + 60_000 ? planned : new Date(Date.now() + 24 * 3600 * 1000);
    return toLocalInputValue(when);
  });

  const editable = EDITABLE.has(post.status) && can("edit_posts");
  const dirty =
    draft.title !== (post.title ?? "") ||
    draft.hook !== (post.hook ?? "") ||
    draft.body !== (post.body ?? "") ||
    draft.cta !== (post.cta ?? "") ||
    cleanList(draft.hashtags).join(",") !== (post.hashtags ?? []).join(",");

  const run = async (label: string, action: () => Promise<unknown>, success: string) => {
    setBusy(label);
    setError("");
    setMessage("");
    try {
      await action();
      setMessage(success);
      await onChanged();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const save = () =>
    run("save", () => editPost(post.id, { ...draft, hashtags: cleanList(draft.hashtags) }), "Changes saved.");

  const reject = () => {
    const reason = window.prompt("What should change? (optional)") ?? null;
    if (reason === null) {
      return;
    }
    void run("reject", () => rejectPost(post.id, reason), "Sent back to draft with your note.");
  };

  const remove = () => {
    if (!window.confirm("Delete this post?")) {
      return;
    }
    setBusy("delete");
    deletePost(post.id)
      .then(onDeleted)
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setBusy(null));
  };

  const image = () =>
    run(
      "image",
      async () => {
        const { task_id } = await createImage(post.id);
        const task = await waitForTask(task_id);
        if (task.status !== "COMPLETED") {
          throw new Error(task.error || "The image could not be created.");
        }
      },
      "Image created."
    );

  const schedule = () =>
    run(
      "schedule",
      () => schedulePost(post.id, new Date(scheduleAt)),
      `Scheduled for ${new Date(scheduleAt).toLocaleString()}.`
    );

  const set = (key: keyof typeof draft) => (value: string | string[]) =>
    setDraft((current) => ({ ...current, [key]: value }));

  const applySuggestion = (patch: DraftPatch, label: string) => {
    setDraft((current) => ({ ...current, ...patch }));
    setError("");
    setMessage(`${label}. Review it and click “Save changes” to keep it.`);
  };

  return (
    <div className="panel card post-editor">
      <div className="post-editor-head">
        <Badge tone={STATUS_TONE[post.status]}>{statusLabel(post.status)}</Badge>
        <span className="muted small">Created {formatDateTime(post.created_at)}</span>
      </div>

      {error && <Notice kind="error">{error}</Notice>}
      {message && <Notice kind="success">{message}</Notice>}
      {post.rejection_reason && post.status === "DRAFT" && (
        <Notice>Rejected: {post.rejection_reason}</Notice>
      )}
      {post.publish_error && <Notice kind="error">Last publish attempt failed: {post.publish_error}</Notice>}
      {post.linkedin_url && (
        <Notice kind="success">
          Published on LinkedIn:{" "}
          <a href={post.linkedin_url} target="_blank" rel="noreferrer">
            open post
          </a>
        </Notice>
      )}

      <div className="form">
        <TextField label="Title (internal)" value={draft.title} onChange={set("title")} disabled={!editable} />
        <TextArea label="Hook (first line)" rows={2} value={draft.hook} onChange={set("hook")} disabled={!editable} />
        <TextArea label="Body" rows={8} value={draft.body} onChange={set("body")} disabled={!editable} />
        <TextField label="Call to action" value={draft.cta} onChange={set("cta")} disabled={!editable} />
        <ListField label="Hashtags" value={draft.hashtags} onChange={set("hashtags")} disabled={!editable} />
      </div>

      <WritingTools
        post={post}
        hashtags={cleanList(draft.hashtags)}
        canApply={editable}
        canRun={EDITABLE.has(post.status) && can("run_agents")}
        onApply={applySuggestion}
        onCarousel={() => void onChanged()}
      />

      {post.image_asset_id && (
        <figure className="post-image">
          <img src={imageUrl(post.image_asset_id)} alt="Generated visual for this post" />
        </figure>
      )}

      <div className="post-actions">
        {editable && (
          <button className="btn btn-primary" type="button" onClick={() => void save()} disabled={!dirty || !!busy}>
            {busy === "save" ? "Saving…" : "Save changes"}
          </button>
        )}
        {post.status === "DRAFT" && can("edit_posts") && (
          <button className="btn" type="button" onClick={() => void run("review", () => submitForReview(post.id), "Sent for review.")} disabled={dirty || !!busy}>
            Send for review
          </button>
        )}
        {["DRAFT", "REVIEW"].includes(post.status) && can("approve_posts") && (
          <button className="btn btn-ok" type="button" onClick={() => void run("approve", () => approvePost(post.id), "Post approved.")} disabled={dirty || !!busy}>
            Approve
          </button>
        )}
        {["REVIEW", "APPROVED"].includes(post.status) && can("approve_posts") && (
          <button className="btn btn-danger" type="button" onClick={reject} disabled={!!busy}>
            Request changes
          </button>
        )}
        {post.image_asset_id && EDITABLE.has(post.status) && can("edit_posts") && (
          <Link className="btn" to={`/create?post=${encodeURIComponent(post.id)}`}>
            Edit poster
          </Link>
        )}
        {EDITABLE.has(post.status) && can("run_agents") && (
          <button className="btn" type="button" onClick={() => void image()} disabled={!!busy}>
            {busy === "image" ? "Creating image…" : post.image_asset_id ? "New image" : "Create image"}
          </button>
        )}
        {(EDITABLE.has(post.status) || post.status === "FAILED") && can("edit_posts") && (
          <button className="btn btn-ghost-danger" type="button" onClick={remove} disabled={!!busy}>
            Delete
          </button>
        )}
      </div>

      {post.status === "APPROVED" && can("publish_posts") && (
        <div className="publish-box">
          <div>
            <strong>Publish</strong>
            <p className="muted small">Post now on the connected LinkedIn account, or pick a time.</p>
          </div>
          <div className="publish-controls">
            <button
              className="btn btn-primary"
              type="button"
              onClick={() => void run("publish", () => publishPost(post.id), "Published on LinkedIn.")}
              disabled={dirty || !!busy}
            >
              {busy === "publish" ? "Publishing…" : "Publish now"}
            </button>
            <input
              type="datetime-local"
              aria-label="Schedule time"
              value={scheduleAt}
              min={toLocalInputValue(new Date())}
              onChange={(event) => setScheduleAt(event.target.value)}
            />
            <button className="btn" type="button" onClick={() => void schedule()} disabled={dirty || !!busy || !scheduleAt}>
              {busy === "schedule" ? "Scheduling…" : "Schedule"}
            </button>
          </div>
        </div>
      )}
      {post.status === "APPROVED" && !can("publish_posts") && (
        <p className="muted small">Approved. An admin can publish or schedule it.</p>
      )}
      {post.planned_at && post.status !== "PUBLISHED" && (
        <p className="muted small">
          Planned for {formatDateTime(post.planned_at)}
          {post.pillar ? ` · pillar: ${post.pillar}` : ""}. Approve it, then schedule it.
        </p>
      )}
      {post.status === "PUBLISHED" && can("edit_posts") && (
        <PostResults post={post} onSaved={() => void onChanged()} />
      )}
      {can("approve_posts") && <ClientApprovalPanel post={post} onChanged={() => void onChanged()} />}
      <OtherNetworks post={post} />
      <CommentsPanel postId={post.id} />
    </div>
  );
}
