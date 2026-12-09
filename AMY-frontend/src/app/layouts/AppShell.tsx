import type { ReactNode } from "react";

/** Full-screen background + frame shared by every page. */
export function AppShell({ children }: { children: ReactNode }) {
  return (
    <main className="amy-shell">
      <div className="noise" />
      <div className="grid-background" />
      {children}
    </main>
  );
}
