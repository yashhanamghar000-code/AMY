import { describe, expect, it } from "vitest";

import { resolveRoute } from "../app/routes";
import { matchPath } from "../app/router";
import { monthGrid } from "../features/calendar/CalendarPage";
import { roleCan } from "../contexts/AuthContext";
import { workspaceSocketUrl } from "../services/integrations/eventSocket";

describe("routing", () => {
  it("matches params", () => {
    expect(matchPath("/invite/:token", "/invite/abc%20d")).toEqual({ token: "abc d" });
    expect(matchPath("/posts", "/calendar")).toBeNull();
  });

  it("resolves routes and falls back to the command center", () => {
    expect(resolveRoute("/settings/team").params).toEqual({ tab: "team" });
    expect(resolveRoute("/nope").route.path).toBe("/");
    expect(resolveRoute("/login").route.public).toBe(true);
  });
});

describe("roles", () => {
  it("follows the backend capability map", () => {
    expect(roleCan("viewer", "edit_posts")).toBe(false);
    expect(roleCan("editor", "edit_posts")).toBe(true);
    expect(roleCan("editor", "approve_posts")).toBe(false);
    expect(roleCan("admin", "publish_posts")).toBe(true);
    expect(roleCan("admin", "manage_billing")).toBe(false);
    expect(roleCan("owner", "manage_billing")).toBe(true);
    expect(roleCan(undefined, "edit_posts")).toBe(false);
  });
});

describe("helpers", () => {
  it("builds full Monday-first weeks for a month", () => {
    const weeks = monthGrid(new Date(2026, 1, 10)); // February 2026 starts on a Sunday
    expect(weeks[0][0].getDay()).toBe(1);
    expect(weeks[0][6].getDate()).toBe(1);
    expect(weeks.every((week) => week.length === 7)).toBe(true);
  });

  it("adds the workspace to the socket URL", () => {
    expect(workspaceSocketUrl("w 1", "ws://x/ws")).toBe("ws://x/ws?workspace=w%201");
    expect(workspaceSocketUrl(null, "ws://x/ws")).toBe("ws://x/ws");
  });
});
