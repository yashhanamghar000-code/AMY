import { useAuth } from "../../contexts/AuthContext";
import { Link, useRouter } from "../router";
import { resolveRoute } from "../routes";

function greeting(date = new Date()): string {
  const hour = date.getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

export function firstName(fullName: string | undefined, email: string | undefined): string {
  const name = (fullName ?? "").trim().split(/\s+/)[0];
  return name || (email ?? "").split("@")[0] || "there";
}

function initials(fullName: string | undefined, email: string | undefined): string {
  const parts = (fullName ?? "").trim().split(/\s+/).filter(Boolean);
  if (parts.length) {
    return parts
      .slice(0, 2)
      .map((p) => p[0])
      .join("")
      .toUpperCase();
  }
  return (email ?? "?")[0].toUpperCase();
}

/** Page header: title (a greeting on Home), company switcher, plan and user. */
export function AppHeader() {
  const { user, workspace, workspaces, selectWorkspace } = useAuth();
  const { pathname, navigate } = useRouter();
  const { route } = resolveRoute(pathname);
  const home = pathname === "/";

  const onWorkspace = (value: string) => {
    if (value === "__new__") {
      navigate("/workspaces/new");
      return;
    }
    selectWorkspace(value);
  };

  return (
    <header className="studio-header app-header">
      <div className="studio-title">
        <h1>
          {!workspace
            ? `Welcome, ${firstName(user?.full_name, user?.email)}`
            : !workspace.onboarding_completed && pathname !== "/workspaces/new"
              ? "Let's set up your company"
              : home
                ? `${greeting()}, ${firstName(user?.full_name, user?.email)}`
                : route.title}
        </h1>
        <small>{workspace ? `${workspace.name} · AI LinkedIn marketing team` : "Set up your company"}</small>
      </div>

      <div className="studio-actions">
        {workspace && (
          <label className="pill pill-select">
            <span className="sr-only">Company workspace</span>
            <select
              className="workspace-select"
              aria-label="Company workspace"
              value={workspace.id}
              onChange={(event) => onWorkspace(event.target.value)}
            >
              {workspaces.map((ws) => (
                <option key={ws.id} value={ws.id}>
                  {ws.name}
                </option>
              ))}
              <option value="__new__">+ Add company…</option>
            </select>
          </label>
        )}
        {workspace && (
          <Link to="/settings/billing" className="pill pill-plan">
            {workspace.plan}
          </Link>
        )}
        <Link to="/settings/account" className="user-chip" title={user?.email}>
          <span className="avatar">{initials(user?.full_name, user?.email)}</span>
          <span className="user-chip-text">
            <strong>{user?.full_name || user?.email}</strong>
            <small>{workspace?.role ?? ""}</small>
          </span>
        </Link>
      </div>
    </header>
  );
}
