import { useCallback, useEffect, useState } from "react";

import { Link } from "../../../app/router";
import { errorMessage } from "../../../components/ui/Form";
import { useAuth } from "../../../contexts/AuthContext";
import { approvePost, listPosts, submitForReview } from "../../../services/api/content";
import type { Post } from "../../../types/content";
import { toDate } from "../../../utils/time";
import { imageUrl } from "../../posts/PostEditor";
import { statusLabel } from "../../posts/PostsPage";

const PRIORITY = ["REVIEW", "DRAFT", "APPROVED"];

/**
 * Newest post that still needs attention (in review, then drafts, then approved);
 * otherwise the newest post of any status, so the tile always shows recent work.
 */
export function pickDraft(posts: Post[]): Post | null {
  const newest = (a: Post, b: Post) =>
    (toDate(b.updated_at ?? b.created_at)?.getTime() ?? 0) - (toDate(a.updated_at ?? a.created_at)?.getTime() ?? 0);
  for (const status of PRIORITY) {
    const match = posts.filter((p) => p.status === status).sort(newest)[0];
    if (match) return match;
  }
  return [...posts].sort(newest)[0] ?? null;
}

/** LinkedIn-style preview of the post that needs attention, with quick actions. */
export function DraftCard({ refreshKey, onCount }: { refreshKey: number; onCount: (n: number) => void }) {
  const { workspace, can } = useAuth();
  const [post, setPost] = useState<Post | null | undefined>(undefined);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const posts = await listPosts();
      setPost(pickDraft(posts));
      onCount(posts.filter((p) => p.status === "REVIEW").length);
    } catch (err) {
      setError(errorMessage(err));
      setPost(null);
    }
  }, [onCount]);

  useEffect(() => {
    void load();
  }, [load, refreshKey]);

  const act = async (action: (id: string) => Promise<unknown>) => {
    if (!post) return;
    setBusy(true);
    setError("");
    try {
      await action(post.id);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const name = workspace?.name ?? "Your company";
  const tags = (post?.hashtags ?? []).map((t) => (t.startsWith("#") ? t : `#${t}`)).join(" ");

  return (
    <article className="tile tile-draft">
      <div className="tile-head">
        <h3>{post && !PRIORITY.includes(post.status) ? "Latest post" : "Draft preview"}</h3>
        {post && <span className={`tag tag-${post.status.toLowerCase()}`}>{statusLabel(post.status)}</span>}
      </div>

      {post === undefined && <div className="li-card li-skeleton" />}

      {post === null && (
        <div className="tile-empty">
          <strong>No posts yet</strong>
          <p>Ask AMY to write a post above — it will appear here for review.</p>
        </div>
      )}

      {post && (
        <>
          <div className="li-card">
            <div className="li-head">
              <span className="li-logo">{name[0]?.toUpperCase()}</span>
              <div>
                <strong>{name}</strong>
                <small>Preview · as it will look on LinkedIn</small>
              </div>
            </div>
            <div className="li-text">
              {post.hook && <p className="li-hook">{post.hook}</p>}
              <p>{post.body}</p>
              {post.cta && <p>{post.cta}</p>}
              {tags && <p className="li-tags">{tags}</p>}
            </div>
            {post.image_asset_id ? (
              <img className="li-image" src={imageUrl(post.image_asset_id)} alt="Generated visual for this post" />
            ) : (
              <div className="li-image li-image-empty">No image yet</div>
            )}
          </div>
          <div className="tile-actions">
            {post.status === "REVIEW" && can("approve_posts") && (
              <button className="btn btn-primary" type="button" disabled={busy} onClick={() => void act(approvePost)}>
                Approve
              </button>
            )}
            {post.status === "DRAFT" && can("edit_posts") && (
              <button
                className="btn btn-primary"
                type="button"
                disabled={busy}
                onClick={() => void act(submitForReview)}
              >
                Send for review
              </button>
            )}
            <Link className="btn" to={`/posts?post=${encodeURIComponent(post.id)}`}>
              {post.status === "APPROVED" ? "Publish or schedule" : PRIORITY.includes(post.status) ? "Open editor" : "View post"}
            </Link>
          </div>
        </>
      )}
      {error && <p className="error-text small">{error}</p>}
    </article>
  );
}
