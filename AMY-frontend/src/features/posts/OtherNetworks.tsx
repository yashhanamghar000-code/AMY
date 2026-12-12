import { useEffect, useState } from "react";

import { errorMessage, Notice } from "../../components/ui/Form";
import { adaptedPosterUrl, getAdaptations } from "../../services/api/platforms";
import type { Post } from "../../types/content";
import type { Network, PostAdaptations } from "../../types/platforms";

/** Versions of the post for Instagram, X and Facebook: copy the text, download the poster size. */
export function OtherNetworks({ post }: { post: Post }) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<PostAdaptations | null>(null);
  const [network, setNetwork] = useState<Network>("instagram");
  const [copied, setCopied] = useState("");
  const [error, setError] = useState("");
  // Reload when the text changes (the post object is replaced after a save).
  const version = `${post.id}:${post.hook ?? ""}:${post.body ?? ""}:${post.cta ?? ""}:${post.image_asset_id ?? ""}`;

  useEffect(() => {
    if (!open) return;
    let alive = true;
    getAdaptations(post.id)
      .then((d) => alive && (setData(d), setError("")))
      .catch((e) => alive && setError(errorMessage(e)));
    return () => {
      alive = false;
    };
  }, [open, version, post.id]);

  const current = data?.versions.find((v) => v.platform === network);

  const copy = async (text: string, key: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(key);
      window.setTimeout(() => setCopied(""), 1500);
    } catch {
      setError("Copying is blocked in this browser. Select the text and copy it.");
    }
  };

  return (
    <details className="review-box networks" onToggle={(e) => setOpen((e.target as HTMLDetailsElement).open)}>
      <summary>Other networks</summary>
      {error && <Notice kind="error">{error}</Notice>}
      {data && current && (
        <div className="networks-body">
          <div className="segmented" role="tablist" aria-label="Network">
            {data.versions.map((v) => (
              <button
                key={v.platform}
                type="button"
                role="tab"
                aria-selected={v.platform === network}
                className={`segment ${v.platform === network ? "selected" : ""}`}
                onClick={() => setNetwork(v.platform)}
              >
                {v.label}
              </button>
            ))}
          </div>
          <p className="muted small">
            {current.length.toLocaleString()} / {current.limit.toLocaleString()} characters
            {current.parts.length > 1 ? ` per post · thread of ${current.parts.length}` : ""} · poster {current.ratio}
          </p>
          {current.notes.map((n) => (
            <p key={n} className="muted small">
              {n}
            </p>
          ))}
          <ol className="network-parts">
            {current.parts.map((part, i) => (
              <li key={i}>
                <pre>{part}</pre>
                <button className="btn btn-small" type="button" onClick={() => void copy(part, `${network}-${i}`)}>
                  {copied === `${network}-${i}` ? "Copied ✓" : current.parts.length > 1 ? `Copy ${i + 1}` : "Copy text"}
                </button>
              </li>
            ))}
          </ol>
          <div className="network-actions">
            {current.parts.length > 1 && (
              <button className="btn btn-small" type="button" onClick={() => void copy(current.parts.join("\n\n"), `${network}-all`)}>
                {copied === `${network}-all` ? "Copied ✓" : "Copy whole thread"}
              </button>
            )}
            {data.has_poster ? (
              <a className="btn btn-small" href={adaptedPosterUrl(post.id, network)} download>
                Download poster ({current.ratio})
              </a>
            ) : (
              <span className="muted small">Create a poster to download it in this size.</span>
            )}
          </div>
          <p className="muted small">{data.note}</p>
        </div>
      )}
    </details>
  );
}
