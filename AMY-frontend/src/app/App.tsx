import { useEffect } from "react";

import { ErrorBoundary } from "../components/common/ErrorBoundary";
import { Loading, Notice } from "../components/ui/Form";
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

  const leavePublicPage = auth.status === "signed-in" && !!route.public && route.path !== "/invite/:token";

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
    <CommandCenterProvider key={auth.workspace?.id ?? "none"}>
      <AgentLiveProvider enabled={!!auth.workspace?.onboarding_completed}>
        <div className={`app-frame ${fullScreen ? "full" : ""}`}>
          <TopNav />
          <ErrorBoundary>{fullScreen ? content : <div className="page-scroll">{content}</div>}</ErrorBoundary>
        </div>
      </AgentLiveProvider>
    </CommandCenterProvider>
  );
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
