import type { ReactNode } from "react";

/** Full-screen frame shared by every page. */
export function AppShell({ children }: { children: ReactNode }) {
  return <main className="amy-shell">{children}</main>;
}
