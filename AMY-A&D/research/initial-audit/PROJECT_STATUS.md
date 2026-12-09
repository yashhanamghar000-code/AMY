# Project Status

*As of commit `f44565d`, audited 2026-12-09.*

## Overall

**Early-stage prototype.** In mock mode the command pipeline, five content agents, approval
flow, direct publishing (mock) and WebSocket events work end-to-end on a single in-memory
process. Persistence, scheduling, authentication, voice (server side), analytics, and most of
the planned frontend are missing or broken. Real-mode (OpenAI/LinkedIn) code exists but was not
exercised (no credentials).

## Feature inventory

| Feature | Frontend | Backend | Status |
|---|---|---|---|
| Command center UI (chat, agent map, activity) | `App.tsx` | `POST /api/amy/command` | **Implemented, verified** (with UI defects TD-08) |
| Voice input | browser Web Speech API | — | **UI-only**, not runtime-verified (needs microphone) |
| Server STT/TTS/wake word | — | placeholders | **Placeholder** |
| Intent routing | local guess | `CommandRouter` | **Implemented, verified**; precedence bugs (TD-06) |
| Task tracking | — | `/api/tasks*` | **Backend-only, verified**; cancel broken (TD-07) |
| Research agent | — | agent + `/api/research*` | Mock **verified**; real mode **implemented, not verified** |
| Competitor analysis | — | agent; `/api/competitors` returns `[]` | **Partially implemented** (results not stored) |
| Keyword/hashtag research | — | agent; `/api/keywords` returns `[]` | **Partially implemented** (results not stored) |
| Content generation | via command | agent + `/api/content*` | Mock **verified** (static text); real **not verified** |
| Creative/image generation | via command | agent + `/api/creative*` | Mock SVG **verified**; real **not verified** |
| Review / approve | — | `/api/content/{id}/review|approve` | **Backend-only, verified**; reject has no route |
| Publish to LinkedIn | — | `/api/linkedin/publish/{id}` | Mock **verified**; real text publish **not verified**; image publish **not implemented**; NL publish **broken** (TD-05) |
| Scheduling | — | `/api/calendar*` | **Broken** (TD-02, TD-04, TD-38) |
| LinkedIn status/account | — | `/api/linkedin/status|account` | Mock verified; real mode **partially broken** (TD-21) |
| LinkedIn OAuth | — | placeholders | **Not implemented** |
| Memory (notes + search) | — | `/api/memory*` | **Backend-only, verified** (keyword match, in-memory) |
| Company/brand profile | — | `/api/memory/company` | **Hardcoded**, verified |
| Analytics | — | `/api/analytics` stub | **Placeholder** |
| Settings | ⚙ no-op | `/api/settings` | Backend-only, verified |
| Health | static pills | `/api/health` | Verified; values mostly hardcoded |
| WebSocket live events | not consumed | `/ws` | **Backend-only, verified** |
| Persistence (PostgreSQL/pgvector) | — | models/alembic | **Broken** (TD-03) |
| Authentication / users / roles | — | placeholders | **Not implemented** |
| Tools layer (web fetch, extractors, ...) | — | `app/tools/*` | **Placeholder** |
| Docker / CI / scripts | — | — | **Placeholder** |

## Working modules (safe to build on)

`orchestrator/router.py`, `orchestrator/executor.py` (core loop), `agents/*` (research,
competitor, keyword, content, creative, linkedin), `providers/*` (mock paths), `services/
in_memory_store.py`, `services/approval_service.py`, `services/memory_service.py`,
`api/websocket.py`, `frontend/src/App.tsx`.

## Known limitations

- Single process, in-memory, single user; restart loses everything except image files.
- No authentication; must stay on `127.0.0.1`; cross-site risk in real mode (SECURITY_AUDIT S-1).
- Real-mode OpenAI model names come from `config.py` defaults or `.env`; not validated here.
- Windows is the intended platform, but its scripts are placeholders; audit ran on Linux.

## Outstanding issues

See `docs/TECHNICAL_DEBT.md` (TD-01 … TD-38) and `docs/SECURITY_AUDIT.md` (S-1 … S-11).
Top five: TD-01 (P0 cross-site publish), TD-02 (scheduler), TD-03 (DB layer), TD-04/05/06
(NL routing/execution), TD-08/09 (frontend doesn't show results / no approval UI).

## Readiness for future work

| Area | Understanding | Notes |
|---|---|---|
| Command routing, executor, agents, providers | High | Fully read and runtime-tested (mock) |
| In-memory store & approval flow | High | Verified |
| Scheduler | High | Root cause of failures identified |
| Frontend | High | Single file; verified with Playwright |
| Real OpenAI behaviour | Medium | Code read; Responses API + strict schema; not executed |
| Real LinkedIn behaviour | Medium | Code read; endpoint/header choices not verified against live API |
| Database design | Medium | Models read; intended relationships partly implicit (no `relationship()`), `Agent` model missing |
| Voice / analytics / tools / security | Low | Only placeholders exist — requirements unknown |
