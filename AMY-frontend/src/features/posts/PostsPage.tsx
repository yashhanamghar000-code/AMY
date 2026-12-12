import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import { useRouter } from "../../app/router";
import { Badge, errorMessage, Loading, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { generatePost, listPosts } from "../../services/api/content";
import type { Post, PostStatus, Tone } from "../../types/content";
import { formatDateTime } from "../../utils/time";
import { waitForTask } from "../../utils/waitForTask";
import { useBrand } from "../../contexts/BrandContext";
import { PostEditor } from "./PostEditor";
import { RepurposePanel } from "./RepurposePanel";

const TONES: { id: Tone | ""; label: string }[] = [
  { id: "", label: "Brand voice" },
  { id: "professional", label: "Professional" },
  { id: "friendly", label: "Friendly" },
  { id: "bold", label: "Bold" },
  { id: "storytelling", label: "Storytelling" },
];

const FILTERS: { label: string; status?: PostStatus }[] = [
  { label: "All" },
  { label: "Drafts", status: "DRAFT" },
  { label: "In review", status: "REVIEW" },
  { label: "Approved", status: "APPROVED" },
  { label: "Scheduled", status: "SCHEDULED" },
  { label: "Published", status: "PUBLISHED" },
];

export const STATUS_TONE: Record<string, string> = {
  DRAFT: "muted",
  REVIEW: "warn",
  APPROVED: "ok",
  SCHEDULED: "info",
  PUBLISHING: "info",
  PUBLISHED: "accent",
  FAILED: "danger",
};

export function statusLabel(status: string): string {
  return status === "REVIEW" ? "in review" : status.replace(/_/g, " ").toLowerCase();
}

export function PostsPage() {
  const { can, workspace } = useAuth();
  const { search, navigate } = useRouter();
  const [filter, setFilter] = useState<PostStatus | undefined>();
  const [posts, setPosts] = useState<Post[] | null>(null);
  const [error, setError] = useState("");
  const [topic, setTopic] = useState("");
  const [generating, setGenerating] = useState(false);
  const [tone, setTone] = useState<Tone | "">("");
  const [repurpose, setRepurpose] = useState(false);
  const [notice, setNotice] = useState("");
  const { brand } = useBrand();
  const selectedId = search.get("post");

  const load = useCallback(async () => {
    try {
      const data = await listPosts(filter, brand?.id);
      setPosts([...data].reverse());
      setError("");
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [filter, brand?.id]);

  useEffect(() => {
    void load();
  }, [load, workspace?.id]);

  const detail = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const stacked = () => typeof window !== "undefined" && window.innerWidth <= 900;
  const select = (id: string | null) => {
    navigate(id ? `/posts?post=${encodeURIComponent(id)}` : "/posts", { replace: true });
    // Phones: list and post are stacked, so jump to the post (or back to the list).
    if (stacked()) {
      window.setTimeout(() => (id ? detail : list).current?.scrollIntoView?.({ block: "start" }), 0);
    }
  };

  const generate = async (event: FormEvent) => {
    event.preventDefault();
    if (!topic.trim()) {
      return;
    }
    setGenerating(true);
    setError("");
    try {
      const { task_id } = await generatePost(topic.trim(), tone || undefined);
      const task = await waitForTask(task_id);
      if (task.status !== "COMPLETED") {
        throw new Error(task.error || "The content agent could not write this post.");
      }
      setTopic("");
      setFilter(undefined);
      const data = await listPosts(undefined, brand?.id);
      setPosts([...data].reverse());
      const created = data.at(-1);
      if (created) {
        select(created.id);
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setGenerating(false);
    }
  };

  const selected = posts?.find((post) => post.id === selectedId) ?? null;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <p className="muted">
            Review what the agents wrote, edit it, approve it and publish or schedule it.
            {brand ? ` Showing posts of ${brand.name}.` : ""}
          </p>
        </div>
        {can("run_agents") && (
          <form className="inline-form" onSubmit={generate}>
            <input
              aria-label="Post topic"
              placeholder="Topic for a new post…"
              value={topic}
              onChange={(event) => setTopic(event.target.value)}
              disabled={generating}
            />
            <select aria-label="Tone" value={tone} onChange={(e) => setTone(e.target.value as Tone | "")} disabled={generating}>
              {TONES.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.label}
                </option>
              ))}
            </select>
            <button className="btn btn-primary" type="submit" disabled={generating || !topic.trim()}>
              {generating ? "Writing…" : "Write post"}
            </button>
            <button className="btn" type="button" onClick={() => setRepurpose((v) => !v)} disabled={generating}>
              Repurpose article
            </button>
          </form>
        )}
      </div>

      {error && <Notice kind="error">{error}</Notice>}
      {notice && <Notice kind="success">{notice}</Notice>}
      {repurpose && (
        <RepurposePanel
          onClose={() => setRepurpose(false)}
          onCreated={(created) => {
            setRepurpose(false);
            setNotice(`${created.length} draft post${created.length === 1 ? "" : "s"} created from the article.`);
            setFilter(undefined);
            void load().then(() => created[0] && select(created[0].id));
          }}
        />
      )}

      <div className="tabs" role="tablist">
        {FILTERS.map((f) => (
          <button
            key={f.label}
            type="button"
            role="tab"
            aria-selected={filter === f.status}
            className={filter === f.status ? "active" : ""}
            onClick={() => setFilter(f.status)}
          >
            {f.label}
          </button>
        ))}
      </div>

      <div className="split">
        <div className="post-list" ref={list}>
          {!posts && !error && <Loading />}
          {posts?.length === 0 && (
            <div className="empty panel card">
              <p>No posts here yet.</p>
              <p className="muted">Write one above, or ask AMY in the Command Center: “Write a LinkedIn post about …”.</p>
            </div>
          )}
          {posts?.map((post) => (
            <button
              key={post.id}
              type="button"
              className={`post-item panel ${post.id === selectedId ? "selected" : ""}`}
              onClick={() => select(post.id)}
            >
              <div className="post-item-top">
                <Badge tone={STATUS_TONE[post.status]}>{statusLabel(post.status)}</Badge>
                <span className="muted small">{formatDateTime(post.created_at)}</span>
              </div>
              <strong>{post.title || post.topic || "Untitled post"}</strong>
              <span className="muted small clamp">{post.hook}</span>
            </button>
          ))}
        </div>
        <div className="post-detail" ref={detail}>
          {selected && (
            <button type="button" className="btn btn-small back-to-list" onClick={() => select(null)}>
              ← All posts
            </button>
          )}
          {selected ? (
            <PostEditor key={selected.id} post={selected} onChanged={load} onDeleted={() => { select(null); void load(); }} />
          ) : (
            <div className="empty panel card">
              <p className="muted">Select a post to review it.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default PostsPage;
