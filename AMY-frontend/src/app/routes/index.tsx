import type { ComponentType } from "react";

import { CommandCenterPage } from "../../features/command-center/CommandCenterPage";

export interface AppRoute {
  path: string;
  title: string;
  component: ComponentType;
}

/**
 * Route table. Only the command center exists today; new feature pages
 * (content review, calendar, research...) are added here. A router
 * library can be introduced once there is more than one page.
 */
export const routes: readonly AppRoute[] = [
  { path: "/", title: "Command Center", component: CommandCenterPage },
];

export function resolveRoute(pathname: string): AppRoute {
  return routes.find((route) => route.path === pathname) ?? routes[0];
}
