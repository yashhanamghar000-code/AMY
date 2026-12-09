import { ErrorBoundary } from "../components/common/ErrorBoundary";
import { AppShell } from "./layouts/AppShell";
import { AppProviders } from "./providers/AppProviders";
import { resolveRoute } from "./routes";

export function App() {
  const { component: Page } = resolveRoute(window.location.pathname);

  return (
    <AppProviders>
      <AppShell>
        <ErrorBoundary>
          <Page />
        </ErrorBoundary>
      </AppShell>
    </AppProviders>
  );
}

export default App;
