import { useEffect, type ReactNode } from "react";

import { Celebration } from "../components/common/Celebration";
import { ErrorBoundary } from "../components/common/ErrorBoundary";
import { Loading, Notice } from "../components/ui/Form";
import { BrandProvider, useBrand } from "../contexts/BrandContext";
import { CommandCenterProvider } from "../contexts/CommandCenterContext";
import { AgentLiveProvider } from "../features/playground/AgentLiveContext";
import { useAuth } from "../contexts/AuthContext";
import { CreateWorkspacePage } from "../features/onboarding/CreateWorkspacePage";
import { OnboardingPage } from "../features/onboarding/OnboardingPage";
import { TopNav } from "./layouts/TopNav";
import { AppShell } from "./layouts/AppShell";
import { AppProviders } from "./providers/AppProviders";
import { resolveRoute } from "./routes";
import { useRouter } from "./router";

function Screen() {
  const auth = useAuth();
  const { pathname, search, navigate } = useRouter();
  const { route, params } = resolveRoute(pathname);

  useEffect(() => {
    document.title = `${route.title} · AMY`;
  }, [route.title]);

  // Invitation and client-approval links stay usable while signed in.
  const leavePublicPage =
    auth.status === "signed-in" && !!route.public && !["/invite/:token", "/approve/:token"].includes(route.path);

  useEffect(() => {
    // Signed out on a private page: go to the login page, then come back.
    if (auth.status === "signed-out" && !route.public) {
      const next = pathname === "/" ? "" : `?next=${encodeURIComponent(pathname + (search.toString() ? `?${search}` : ""))}`;
      navigate(`/login${next}`, { replace: true });
    }
    // Already signed in on the login/signup page.
    if (leavePublicPage) {
      navigate(search.get("next") || "/", { replace: true });
    }
  }, [auth.status, route.public, leavePublicPage, pathname, search, navigate]);

  if (auth.status === "loading") {
    return <Loading label="Starting AMY…" />;
  }
  if (auth.status === "offline") {
    return (
      <div className="page narrow">
        <Notice kind="error">Cannot reach the AMY server. Make sure the backend is running, then reload.</Notice>
      </div>
    );
  }

  if (route.public) {
    if (leavePublicPage) {
      return null;
    }
    return <ErrorBoundary>{route.render(params)}</ErrorBoundary>;
  }
  if (auth.status !== "signed-in") {
    return null;
  }

  let content = route.render(params);
  let fullScreen = !!route.fullScreen;
  if (!auth.workspace) {
    content = <CreateWorkspacePage />;
    fullScreen = false;
  } else if (!auth.workspace.onboarding_completed && route.path !== "/workspaces/new") {
    content = <OnboardingPage />;
    fullScreen = false;
  }

  return (
    // key: switching company resets every page's state and the live socket
    <BrandProvider key={auth.workspace?.id ?? "none"} workspaceId={auth.workspace?.id ?? null}>
      <CommandCenterProvider key={auth.workspace?.id ?? "none"}>
        <AgentLiveProvider enabled={!!auth.workspace?.onboarding_completed}>
          <div className={`app-frame ${fullScreen ? "full" : ""}`}>
            <TopNav />
            <Celebration />
            <BrandScoped>
              <ErrorBoundary>{fullScreen ? content : <div className="page-scroll">{content}</div>}</ErrorBoundary>
            </BrandScoped>
          </div>
        </AgentLiveProvider>
      </CommandCenterProvider>
    </BrandProvider>
  );
}

/** Switching brand reloads the page's data (pages remount). */
function BrandScoped({ children }: { children: ReactNode }) {
  const { brand, ready } = useBrand();
  if (!ready) return <Loading />;
  return <div className="brand-scope" key={brand?.id ?? "all"}>{children}</div>;
}

export function App() {
  return (
    <AppProviders>
      <AppShell>
        <Screen />
      </AppShell>
    </AppProviders>
  );
}

export default App;
