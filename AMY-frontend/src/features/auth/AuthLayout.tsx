import type { ReactNode } from "react";

/** Split screen: brand story on the left, the form card on the right. */
export function AuthLayout({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <div className="auth-page">
      <section className="auth-hero" aria-hidden="true">
        <div className="brand">
          <div className="brand-mark">A</div>
          <div>
            <div className="brand-name">AMY</div>
            <div className="brand-subtitle">AI LinkedIn marketing team</div>
          </div>
        </div>
        <div>
          <h2>Your company's LinkedIn, written, designed and scheduled by AI.</h2>
          <p>Tell AMY what you want to say. Specialist agents research, write in your brand voice, create the visual and publish — after your approval.</p>
        </div>
        <ul className="auth-points">
          <li>Research, keywords and competitor insight</li>
          <li>Posts and images in your brand voice</li>
          <li>Team review, approval and scheduling</li>
        </ul>
      </section>
      <section className="auth-side">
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
      </section>
    </div>
  );
}
