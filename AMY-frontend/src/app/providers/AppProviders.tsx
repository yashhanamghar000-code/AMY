import type { ReactNode } from "react";

import { AuthProvider } from "../../contexts/AuthContext";
import { RouterProvider } from "../router";

/** Composition root for global React context providers. */
export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <RouterProvider>
      <AuthProvider>{children}</AuthProvider>
    </RouterProvider>
  );
}
