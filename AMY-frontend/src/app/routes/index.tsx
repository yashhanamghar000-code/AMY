import type { ReactElement } from "react";

import { ClientApprovalPage } from "../../features/approve/ClientApprovalPage";
import { AcceptInvitePage } from "../../features/auth/AcceptInvitePage";
import { LoginPage } from "../../features/auth/LoginPage";
import { SignupPage } from "../../features/auth/SignupPage";
import { AnalyticsPage } from "../../features/analytics/AnalyticsPage";
import { CalendarPage } from "../../features/calendar/CalendarPage";
import { CreatePage } from "../../features/create/CreatePage";
import { CreateWorkspacePage } from "../../features/onboarding/CreateWorkspacePage";
import { PlaygroundPage } from "../../features/playground/PlaygroundPage";
import { PostsPage } from "../../features/posts/PostsPage";
import { ResearchPage } from "../../features/research/ResearchPage";
import { SettingsPage } from "../../features/settings/SettingsPage";
import { matchPath } from "../router";

export interface AppRoute {
  path: string;
  title: string;
  /** Public pages render without a session. */
  public?: boolean;
  /** Full-screen pages (the playground) manage their own layout. */
  fullScreen?: boolean;
  render: (params: Record<string, string>) => ReactElement;
}

/** Route table. Order matters: the first match wins. */
export const routes: readonly AppRoute[] = [
  { path: "/login", title: "Sign in", public: true, render: () => <LoginPage /> },
  { path: "/signup", title: "Create account", public: true, render: () => <SignupPage /> },
  { path: "/invite/:token", title: "Invitation", public: true, render: (p) => <AcceptInvitePage token={p.token} /> },
  { path: "/approve/:token", title: "Review a post", public: true, render: (p) => <ClientApprovalPage token={p.token} /> },
  { path: "/", title: "Playground", fullScreen: true, render: () => <PlaygroundPage /> },
  { path: "/create", title: "Create", render: () => <CreatePage /> },
  { path: "/posts", title: "Posts", render: () => <PostsPage /> },
  { path: "/calendar", title: "Calendar", render: () => <CalendarPage /> },
  { path: "/research", title: "Research", render: () => <ResearchPage /> },
  { path: "/analytics", title: "Analytics", render: () => <AnalyticsPage /> },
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
