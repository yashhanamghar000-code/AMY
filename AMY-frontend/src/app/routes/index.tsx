import type { ReactElement } from "react";

import { AcceptInvitePage } from "../../features/auth/AcceptInvitePage";
import { LoginPage } from "../../features/auth/LoginPage";
import { SignupPage } from "../../features/auth/SignupPage";
import { CalendarPage } from "../../features/calendar/CalendarPage";
import { CommandCenterPage } from "../../features/command-center/CommandCenterPage";
import { CreateWorkspacePage } from "../../features/onboarding/CreateWorkspacePage";
import { PostsPage } from "../../features/posts/PostsPage";
import { SettingsPage } from "../../features/settings/SettingsPage";
import { matchPath } from "../router";

export interface AppRoute {
  path: string;
  title: string;
  /** Public pages render without a session. */
  public?: boolean;
  /** Full-height pages manage their own layout (no scrolling page wrapper). */
  fullHeight?: boolean;
  render: (params: Record<string, string>) => ReactElement;
}

/** Route table. Order matters: the first match wins. */
export const routes: readonly AppRoute[] = [
  { path: "/login", title: "Sign in", public: true, render: () => <LoginPage /> },
  { path: "/signup", title: "Create account", public: true, render: () => <SignupPage /> },
  { path: "/invite/:token", title: "Invitation", public: true, render: (p) => <AcceptInvitePage token={p.token} /> },
  { path: "/", title: "Command Center", fullHeight: true, render: () => <CommandCenterPage /> },
  { path: "/posts", title: "Posts", render: () => <PostsPage /> },
  { path: "/calendar", title: "Calendar", render: () => <CalendarPage /> },
  { path: "/settings", title: "Settings", render: () => <SettingsPage /> },
  { path: "/settings/:tab", title: "Settings", render: (p) => <SettingsPage tab={p.tab} /> },
  { path: "/workspaces/new", title: "Add company", render: () => <CreateWorkspacePage /> },
];

export function resolveRoute(pathname: string): { route: AppRoute; params: Record<string, string> } {
  for (const route of routes) {
    const params = matchPath(route.path, pathname);
    if (params) {
      return { route, params };
    }
  }
  return { route: routes.find((r) => r.path === "/")!, params: {} };
}
