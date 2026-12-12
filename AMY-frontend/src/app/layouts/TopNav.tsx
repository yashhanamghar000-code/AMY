import { useEffect, useRef, useState } from "react";

import { useAuth } from "../../contexts/AuthContext";
import { MODE_LABEL, intentLabel } from "../../features/playground/agentModel";
import { useAgentLive } from "../../features/playground/AgentLiveContext";
import { Link, useRouter } from "../router";
import { NotificationsBell } from "./NotificationsBell";
import { useBrand } from "../../contexts/BrandContext";

const NAV = [
  { to: "/", label: "Playground" },
  { to: "/create", label: "Create" },
  { to: "/posts", label: "Posts" },
  { to: "/calendar", label: "Calendar" },
  { to: "/research", label: "Research" },
  { to: "/analytics", label: "Analytics" },
  { to: "/settings", label: "Settings" },
];

/** Agencies: which brand AMY works for (hidden when the company has no brands). */
function BrandPicker() {
  const { brands, brand, selectBrand } = useBrand();
  if (brands.length === 0) return null;
  return (
    <select
      className="tn-brand"
      aria-label="Brand"
      value={brand?.id ?? ""}
      onChange={(event) => selectBrand(event.target.value || null)}
      title="AMY writes and designs for this brand"
    >
      <option value="">All brands (company profile)</option>
      {brands.map((b) => (
        <option key={b.id} value={b.id}>
          {b.name}
        </option>
      ))}
    </select>
  );
}

export function isActive(pathname: string, to: string): boolean {
  return to === "/" ? pathname === "/" : pathname === to || pathname.startsWith(`${to}/`);
}

export function firstName(fullName: string | undefined, email: string | undefined): string {
  const name = (fullName ?? "").trim().split(/\s+/)[0];
  return name || (email ?? "").split("@")[0] || "there";
}

function initials(fullName: string | undefined, email: string | undefined): string {
  const parts = (fullName ?? "").trim().split(/\s+/).filter(Boolean);
  if (parts.length) return parts.slice(0, 2).map((p) => p[0]).join("").toUpperCase();
  return (email ?? "?")[0].toUpperCase();
}

/** Compact floating navigation: logo, pages, live agent status, current task, profile. */
export function TopNav() {
  const { user, workspace, workspaces, selectWorkspace, logout } = useAuth();
  const { view } = useAgentLive();
  const { pathname, navigate } = useRouter();
  const [open, setOpen] = useState(false);
  const menu = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (event: MouseEvent) => {
      if (!menu.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  useEffect(() => setOpen(false), [pathname]);

  // Phones: the links scroll sideways; keep the current page's link visible.
  const links = useRef<HTMLElement>(null);
  useEffect(() => {
    const active = links.current?.querySelector<HTMLElement>("a.active");
    if (active && links.current && links.current.scrollWidth > links.current.clientWidth) {
      links.current.scrollLeft = active.offsetLeft - (links.current.clientWidth - active.offsetWidth) / 2;
    }
  }, [pathname]);

  const task = view.current;

  return (
    <header className="topnav app-header">
      <Link to="/" className="tn-logo" aria-label="AMY playground">
        <span className="tn-mark">A</span>
        <span>AMY</span>
      </Link>

      <nav className="tn-links" aria-label="Main" ref={links}>
        {NAV.map((item) => (
          <Link key={item.to} to={item.to} className={isActive(pathname, item.to) ? "active" : ""}>
            {item.label}
          </Link>
        ))}
      </nav>

      <Link to="/" className={`tn-status mode-${view.mode}`} title={view.activity}>
        <i />
        {MODE_LABEL[view.mode]}
      </Link>
      <span className="tn-task" title={task?.command}>
        {task ? task.command || intentLabel(task.intent) : workspace ? "No active task" : ""}
      </span>

      <BrandPicker />
      <NotificationsBell />

      <div className="tn-profile" ref={menu}>
        <button type="button" className="tn-avatar" onClick={() => setOpen(!open)} aria-expanded={open} aria-label="Profile">
          <span>{initials(user?.full_name, user?.email)}</span>
          <small>{workspace?.name}</small>
        </button>
        {open && (
          <div className="tn-menu" role="menu">
            <div className="tn-menu-user">
              <strong>{user?.full_name || user?.email}</strong>
              <small>{user?.email}</small>
              {workspace && <small className="cap">{workspace.role} · {workspace.plan} plan</small>}
            </div>
            {workspace && (
              <label className="tn-menu-field">
                <span>Company</span>
                <select
                  aria-label="Company workspace"
                  value={workspace.id}
                  onChange={(event) =>
                    event.target.value === "__new__" ? navigate("/workspaces/new") : selectWorkspace(event.target.value)
                  }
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
            <Link to="/settings/account">My account</Link>
            <Link to="/settings/billing">Plan & usage</Link>
            <button type="button" onClick={() => void logout()}>
              Sign out
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
