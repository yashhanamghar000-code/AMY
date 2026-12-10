import type { ReactNode } from "react";

/** Dark translucent window in the playground style. */
export function FloatingPanel({
  title,
  className = "",
  onClose,
  actions,
  children,
}: {
  title: string;
  className?: string;
  onClose?: () => void;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className={`fp ${className}`} aria-label={title}>
      <header className="fp-head">
        <span className="fp-title">{title}</span>
        <span className="fp-actions">
          {actions}
          {onClose && (
            <button type="button" className="fp-x" onClick={onClose} aria-label={`Close ${title}`}>
              ×
            </button>
          )}
        </span>
      </header>
      <div className="fp-body">{children}</div>
    </section>
  );
}

export function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="fp-row">
      <span>{label}</span>
      <div>{children}</div>
    </div>
  );
}

export function Progress({ value }: { value: number }) {
  const v = Math.max(0, Math.min(100, value));
  return (
    <div className="fp-progress" role="progressbar" aria-valuenow={v} aria-valuemin={0} aria-valuemax={100}>
      <i style={{ width: `${v}%` }} />
    </div>
  );
}
