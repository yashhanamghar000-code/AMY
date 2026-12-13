# CLAUDE.md — AMY-frontend

React 19 + TypeScript 5.8 + Vite 6 app: auth, onboarding, Home ("Pixel Playground"), posts, calendar, settings.
Design: "Pixel Playground" — a top-down pixel-art office on a canvas: AMY (the lead) plus one pixel person per real backend agent module (research, competitor, keyword, content, image, LinkedIn) and the scheduler; floating panels, top nav; tokens are CSS variables at the top of `styles/global.css`.
Architecture: `../AMY-A&D/architecture/LLD/LLD.md` §2.

## Commands (from `AMY-frontend/`)

```bash
npm ci
npm run dev         # http://127.0.0.1:5173, proxies /api and /ws to VITE_API_PROXY_TARGET (default :8000)
npm run typecheck   # tsc --noEmit
npm test            # vitest run (jsdom)
npm run build       # typecheck + vite build → dist/
npm run website:dev    # public website (aamy.online) on :5174
npm run website:build  # → dist-website/ (static, Cloudflare Pages)
```

## Structure (`src/`)

| Folder | Put here |
|---|---|
| `app/` | composition root + auth gating (`App.tsx`), `router/` (small History-API router), `routes/` table, `providers/`, `layouts/` (`TopNav`: links, AMY status, profile/company menu) |
| `features/<feature>/` | a page + its components (e.g. `playground/`: `agentModel.ts` (AMY), `team.ts` (specialists), `AgentLiveContext`, `engine/` (office renderer, sprites, path-finding controller), `components/`) |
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
  The UI shows model availability from `/models/status`; model names/GPU only
  when the API returns them (admins). Never show service URLs or ports.
* Create page (`features/create/`): campaign progress comes only from real
  `agent.*`/`task.*` events of that task (`campaignProgress.ts`); poster edits use
  `renderPoster` (no new image), files via `assetUrl(id, format, download)`.
  Templates/backgrounds/charts/picture edits live in `PosterStudio.tsx`; chart numbers from research
  only via `getResearchFigures` (found word for word), never invented.
* Research (`features/research/ResearchPage.tsx`): library, trend radar, competitor watch;
  `SourceList`/`QualityBadge` show the backend's source quality (never computed in the UI).
* Analytics (`features/analytics/AnalyticsPage.tsx`): only `/analytics/*` numbers (results typed in by the
  team); never estimate or invent reach; show the backend's notes on sample size / confidence.
* Brands: `contexts/BrandContext` (picker in `TopNav`); the client sends `X-AMY-Brand` only with the
  current workspace. Client approval page `/approve/:token` is public: call it with `workspaceId: null`.
* Other networks (`features/posts/OtherNetworks.tsx`): text from `/content/{id}/adaptations` (never rewritten in
  the UI), poster download via `adaptedPosterUrl`. AMY does not post to these networks.
* Playground extras: `StandupCard` (GET `/standup`, opens once a day), speech bubbles from `workerActivity`,
  `components/common/Celebration` (confetti only on a real `post.published`). Voice: `hooks/useVoiceInput`
  (server speech model when `/voice/status` says `server`, else browser speech).
* Calendar (`features/calendar/PlanningPanels.tsx`): autopilot, planned posts, recurring tasks,
  pillars, "When to post" (show the `basis` label: general guidance vs. your results; never invent
  numbers). Notifications bell (`app/layouts/NotificationsBell.tsx`) reloads on `notification.created`.
* Handle both backend error shapes through `ApiError` (already done by the client).
* Use the design tokens (`var(--accent)`, `--surface`, `--radius` …) in `styles/global.css`; no new colours inline.
  Shared classes: `panel card`, `btn btn-primary`, `badge-*`, `field`, `notice`, playground `fp` floating panels.
* Playground: **one character per real agent** — AMY plus the modules in `app/agents/*` and the
  scheduler (`team.ts` `WORKERS`). Add a character only when the backend has that agent.
  States come only from real events / `GET /tasks` (`agentModel.ts`, `team.ts`); never add fake
  employees, fake activity or random state changes.
* Website (`website/index.html`, `src/website/`): static page for aamy.online, no API calls; the hero runs the
  real `PlaygroundEngine` (`moveCamera: false`) fed by `src/website/demo.ts`, a scripted replay shown with a
  "Demo replay" tag. Never use that demo in the app. Sign-in links → `VITE_APP_URL` (default https://app.aamy.online).
* Add/adjust tests for new services, reducers and flows; run typecheck + tests + build.
