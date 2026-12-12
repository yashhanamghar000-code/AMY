import { useEffect, useMemo, useRef, useState } from "react";

import { useAgentLive } from "../../features/playground/AgentLiveContext";

const PIECES = 70;
const COLORS = ["var(--accent)", "var(--ok)", "var(--warn)", "var(--violet)", "var(--cyan)"];

function prefersReducedMotion(): boolean {
  return typeof window !== "undefined" && !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

/** Confetti when a post is really published (live `post.published` event only). */
export function Celebration() {
  const { state } = useAgentLive();
  const seen = useRef(state.postSignal?.at ?? null);
  const [burst, setBurst] = useState<number | null>(null);

  useEffect(() => {
    const signal = state.postSignal;
    if (!signal || signal.at === seen.current) return;
    seen.current = signal.at;
    if (!signal.ok) return;
    setBurst(signal.at);
    const timer = window.setTimeout(() => setBurst(null), 3500);
    return () => window.clearTimeout(timer);
  }, [state.postSignal]);

  const pieces = useMemo(
    () =>
      Array.from({ length: PIECES }, (_, i) => ({
        left: (i * 37) % 100,
        delay: ((i * 53) % 60) / 100,
        drift: ((i * 29) % 80) - 40,
        color: COLORS[i % COLORS.length],
        size: 6 + (i % 3) * 2,
      })),
    []
  );

  if (burst === null) return null;
  const reduced = prefersReducedMotion();
  return (
    <div className="celebration" role="status" aria-live="polite" data-burst={burst}>
      <div className="celebration-toast">🎉 Published on LinkedIn</div>
      {!reduced &&
        pieces.map((p, i) => (
          <span
            key={i}
            className="confetti"
            style={{
              left: `${p.left}%`,
              width: p.size,
              height: p.size * 0.6,
              background: p.color,
              animationDelay: `${p.delay}s`,
              ["--drift" as string]: `${p.drift}vw`,
            }}
          />
        ))}
    </div>
  );
}
