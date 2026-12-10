# CLAUDE.md — AMY-frontend

React 19 + TypeScript 5.8 + Vite 6 app: auth, onboarding, Home ("Pixel Playground"), posts, calendar, settings.
Design: "Pixel Playground" — dark isometric pixel world on a canvas, one pixel character = AMY (the only agent), floating panels, top nav; tokens are CSS variables at the top of `styles/global.css`.
Architecture: `../AMY-A&D/architecture/LLD/LLD.md` §2.

## Commands (from `AMY-frontend/`)

```bash
npm ci
npm run dev         # http://127.0.0.1:5173, proxies /api and /ws to VITE_API_PROXY_TARGET (default :8000)
npm run typecheck   # tsc --noEmit
npm test            # vitest run (jsdom)
npm run build       # typecheck + vite build → dist/
```

## Structure (`src/`)

| Folder | Put here |
|---|---|
| `app/` | composition root + auth gating (`App.tsx`), `router/` (small History-API router), `routes/` table, `providers/`, `layouts/` (`TopNav`: links, AMY status, profile/company menu) |
| `features/<feature>/` | a page + its components (e.g. `playground/`: `agentModel.ts`, `AgentLiveContext`, `engine/`, `components/`) |
| `components/common`, `components/ui` | reusable components with no feature logic |
| `services/api/` | **all HTTP calls** — via `apiRequest` in `client.ts`; one module per resource |
| `services/integrations/` | WebSocket and other external channels |
| `store/` | pure reducers/actions (unit-testable) |
| `contexts/` | `AuthContext` (session, workspaces, `can()`), `CommandCenterContext` |
| `hooks/` | reusable hooks (`useTaskTracker`, `useSpeechRecognition`) |
| `types/` | API contracts and shared types |
| `constants/`, `utils/`, `config/env.ts` | static data, helpers, `VITE_*` config |
| `tests/` | `*.test.ts(x)` |

## Rules
* Never call `fetch` directly in components — add a function in `services/api/`.
  The client adds the session cookie, `X-AMY-Client` and `X-AMY-Workspace`.
* Hide actions the role can't do with `useAuth().can(...)` (the backend enforces it anyway).
* Never hardcode a company name; show the workspace's data.
* API base URL comes from `VITE_API_BASE_URL` (default `/api/v1`); never hardcode hosts.
* `VITE_*` values are public (bundled). **No API keys or secrets in the frontend.**
  The UI must not mention which AI vendor the backend uses.
* Handle both backend error shapes through `ApiError` (already done by the client).
* Use the design tokens (`var(--accent)`, `--surface`, `--radius` …) in `styles/global.css`; no new colours inline.
  Shared classes: `panel card`, `btn btn-primary`, `badge-*`, `field`, `notice`, playground `fp` floating panels.
* Playground: **one character only, AMY**. Its state must come from real events / `GET /tasks`
  via `agentModel.ts`; never add fake agents, fake activity or random state changes.
* Add/adjust tests for new services, reducers and flows; run typecheck + tests + build.
