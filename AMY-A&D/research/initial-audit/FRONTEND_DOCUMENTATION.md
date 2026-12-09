# Frontend Documentation

*Verified against `frontend/` at commit `f44565d`.*

## Stack and build

| Item | Value | Evidence |
|---|---|---|
| Framework | React 19 (`react`, `react-dom` ^19.1) | `package.json:14-15` |
| Language | TypeScript 5.8, `strict: true`, `allowJs: false` | `tsconfig.json` |
| Bundler / dev server | Vite 6, `@vitejs/plugin-react`; host 127.0.0.1:5173 | `vite.config.ts` |
| API proxy | `/api` → `http://127.0.0.1:8000` | `vite.config.ts:11-16` |
| Styling | Plain CSS, `src/styles.css` (868 lines, dark "command center" theme) | `main.tsx:4` |
| Tailwind | **Not used** — `tailwind.config.js` is `module.exports = {}`; tailwind not a dependency | |
| Unused deps | `axios`, `framer-motion`, `lucide-react` — never imported | grep of `src/` |
| Routing / state lib / forms | None | |
| Tests / linter | None configured | `package.json` scripts: dev, build, preview |

Scripts: `npm run dev`, `npm run build` (`tsc -b && vite build`), `npm run preview`.
Note: `tsc -b` writes `frontend/tsconfig.tsbuildinfo`, which **is tracked in git** — running
the build dirties the working tree. `npx tsc --noEmit -p .` type-checks without writing.

## Entry point and structure

- `index.html` → `<div id="root">` + `/src/main.tsx`.
- `src/main.tsx` renders `<App />` inside `React.StrictMode`.
- `src/App.tsx` (891 lines) is **the entire UI**: types, static data, helpers, state, handlers,
  and JSX in one component.
- `src/hooks/*`, `src/services/api/*`, `src/services/websocket.*`, `src/stores/*`, `src/types/*`
  — every file is a one-line placeholder, and each exists **twice** (`.js` and `.ts`).
- `src/components/**`, `src/pages/**`, `src/assets`, `src/config`, `src/constants`, `src/utils`,
  `public/*` — `.gitkeep` only.

## Layout (single page, no routes)

| Region | CSS class | Content |
|---|---|---|
| Top bar | `.topbar` | Brand, "SYSTEM ONLINE" pill (static), AGENTS `06` (hardcoded), TASK = `systemState`, ⚙ button (**no handler**) |
| Left sidebar | `.sidebar` | 6 agent buttons; clicking sends `"Activate <Name> agent"`; footer shows "Voice interface ON / Wake word READY" (static text) |
| Center stage | `.center-stage` | Animated orbit "agent world" with AMY core + 6 clickable agent nodes (`div` with `onClick`) |
| Activity panel | `.activity-panel` | Last 6 local activity entries |
| Chat panel | `.chat-panel` | Message list, 3 quick-command buttons, textarea + mic + SEND |
| Bottom bar | `.bottom-bar` | Voice state, active agent |

Responsive: `@media (max-width:1100px)` and `(max-width:900px)` (`styles.css:821,831`) stack the
layout; verified no horizontal overflow at 390px width.

## State (all local `useState` in `App`)

`command`, `activeAgent`, `systemState` (`READY|WORKING|ERROR`), `listening`, `activities[]`,
`messages[]`; `activeAgentInfo` via `useMemo`. Nothing is persisted (no localStorage).

## UI → API communication

Only one call exists: `runCommand()` (`App.tsx:189-346`).

```
User types / clicks quick command / clicks agent / speaks
  → runCommand(text)
      detectAgent(text)  — local keyword guess, sets activeAgent + "WORKING" immediately
      fetch("/api/amy/command", {method:"POST", body:{message:text}})
        → Vite proxy → FastAPI amy.command → CommandRouter → TaskExecutor (bg)
      on success: map data.intent → agent id (intentToAgent), fallback = local guess
                  push chat message "<Agent> Agent activated. Task <id> is now running."
      on error / success:false: systemState "ERROR", message "couldn't reach the AMY backend"
```

Voice: `startVoice()` (`App.tsx:356-428`) uses `window.SpeechRecognition ||
webkitSpeechRecognition`, `lang="en-IN"`, single utterance, then calls `runCommand(transcript)`.
Unsupported browsers get an `alert()`. No server-side voice is involved.

## Verified behaviours and defects (Playwright, 2026-12-09)

| # | Observation |
|---|---|
| F1 | Page loads, no console errors (only Vite HMR debug logs). |
| F2 | Command round-trip works; backend task id shown in chat. |
| F3 | **Task completion is never shown** — `systemState` stays `WORKING` and the agent stays "active" forever; UI never calls `/api/tasks/{id}` or opens `/ws`. Results (posts, research) are never displayed. |
| F4 | **Misleading activation** — "Activate Creative agent"/"Activate LinkedIn agent" are classified `GENERAL` by the backend (no agent runs), but the UI falls back to its local guess and says "Creative Agent activated… now running". |
| F5 | Every failure path (non-2xx, `success:false`, network error) shows the same "couldn't reach the AMY backend… port 8000" message, even when the backend responded with an error. (Empty input is blocked client-side, so `EMPTY_COMMAND` is never seen.) |
| F6 | ⚙ settings button does nothing. Static "SYSTEM ONLINE", "AGENTS 06", "Wake word READY" are not driven by `/api/health` or `/api/voice/status`. |
| F7 | No UI for reviewing/approving/publishing/scheduling posts, research, assets, memory or calendar — those exist only as API endpoints. |
| F8 | Accessibility: ⚙ button has no accessible name; textarea has no label/aria-label; 6 agent nodes are clickable `div`s (not keyboard-focusable); chat list uses array index as React key. |
| F9 | `detectAgent` keyword list (`App.tsx:68-112`) diverges from backend `CommandRouter` regexes — two sources of truth for intent. |

## Hardcoded / mock values

Agent list and roles (`App.tsx:23-66`), initial activity and greeting messages, AGENTS count
`06`, status pills, quick commands ("Research AI trends on LinkedIn", "Find competitor posts",
"Create a LinkedIn post"), speech language `en-IN`, error text referencing port 8000.
