import type { ReactNode } from "react";

export function AuthLayout({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <div className="auth-page">
      <div className="auth-card panel">
        <div className="brand auth-brand">
          <div className="brand-mark">A</div>
          <div>
            <div className="brand-name">AMY</div>
            <div className="brand-subtitle">AI LinkedIn marketing team</div>
          </div>
        </div>
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
        {children}
      </div>
    </div>
  );
}
