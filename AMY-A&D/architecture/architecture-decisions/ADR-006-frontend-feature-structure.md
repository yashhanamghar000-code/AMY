# ADR-006 — Feature-based frontend with reducer + context

**Status:** Accepted (2026-12-09)

## Context
The UI was a single 891-line component with inline fetch and types; ~110
placeholder files duplicated as `.js` and `.ts`.

## Decision
`app/` (composition), `features/<feature>/` (pages + components),
`services/api` (one HTTP client), `services/integrations` (WebSocket),
`store/` (pure reducer), `contexts/` (wiring), `types/`, `constants/`, `config/env.ts`.
No router or state library until there is more than one page.
Markup and CSS classes kept identical so the UI looks the same.

## Consequences
+ Testable units (reducer, client) and typed contracts; easy to add features.
− A router (e.g. React Router) will be needed when review/calendar pages arrive.
