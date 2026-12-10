import { Icon } from "../../components/ui/Icon";
import { useAuth } from "../../contexts/AuthContext";
import { Link, useRouter } from "../router";

const NAV = [
  { to: "/", label: "Home", icon: "home" },
  { to: "/posts", label: "Posts", icon: "posts" },
  { to: "/calendar", label: "Calendar", icon: "calendar" },
  { to: "/settings", label: "Settings", icon: "settings" },
];

export function isActive(pathname: string, to: string): boolean {
  return to === "/" ? pathname === "/" : pathname === to || pathname.startsWith(`${to}/`);
}

/** Left icon rail: brand mark, main navigation, sign out. */
export function AppRail() {
  const { logout } = useAuth();
  const { pathname } = useRouter();

  return (
    <aside className="rail">
      <Link to="/" className="rail-logo" aria-label="AMY home">
        <span className="rail-mark">A</span>
      </Link>
      <nav className="rail-nav" aria-label="Main">
        {NAV.map((item) => (
          <Link key={item.to} to={item.to} className={`rail-item ${isActive(pathname, item.to) ? "active" : ""}`}>
            <Icon name={item.icon} />
            <span>{item.label}</span>
          </Link>
        ))}
      </nav>
      <button className="rail-item rail-bottom" type="button" onClick={() => void logout()}>
        <Icon name="logout" />
        <span>Sign out</span>
      </button>
    </aside>
  );
}
