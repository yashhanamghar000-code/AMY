import { Link, useRouter } from "../router";
import { useAuth } from "../../contexts/AuthContext";

const NAV = [
  { to: "/", label: "Command Center" },
  { to: "/posts", label: "Posts" },
  { to: "/calendar", label: "Calendar" },
  { to: "/settings", label: "Settings" },
];

function isActive(pathname: string, to: string): boolean {
  return to === "/" ? pathname === "/" : pathname === to || pathname.startsWith(`${to}/`);
}

/** Top bar for signed-in pages: brand, navigation, workspace switcher, user. */
export function AppHeader() {
  const { user, workspace, workspaces, selectWorkspace, logout } = useAuth();
  const { pathname, navigate } = useRouter();

  const onWorkspace = (value: string) => {
    if (value === "__new__") {
      navigate("/workspaces/new");
      return;
    }
    selectWorkspace(value);
  };

  return (
    <header className="topbar app-header">
      <div className="brand">
        <div className="brand-mark">A</div>
        <div>
          <div className="brand-name">AMY</div>
          <div className="brand-subtitle">{workspace?.name ?? "AI marketing team"}</div>
        </div>
      </div>

      <nav className="topbar-center main-nav" aria-label="Main">
        {NAV.map((item) => (
          <Link key={item.to} to={item.to} className={isActive(pathname, item.to) ? "active" : ""}>
            {item.label}
          </Link>
        ))}
      </nav>

      <div className="topbar-right">
        {workspace && (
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
        )}
        <div className="metric" title={user?.email}>
          <span>{workspace?.role?.toUpperCase() ?? ""}</span>
          <strong>{user?.full_name || user?.email}</strong>
        </div>
        <button className="btn btn-small" type="button" onClick={() => void logout()}>
          Sign out
        </button>
      </div>
    </header>
  );
}
