import type { ReactNode } from "react";

import { CommandCenterProvider } from "../../contexts/CommandCenterContext";

/** Composition root for global React context providers. */
export function AppProviders({ children }: { children: ReactNode }) {
  return <CommandCenterProvider>{children}</CommandCenterProvider>;
}
