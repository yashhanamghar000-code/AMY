# Test Strategy and Results

## Strategy
| Level | Tooling | Scope |
|---|---|---|
| Backend unit | pytest | router, AI mock provider, AI factory/config, AI manager (retry/timeout), Claude provider with fake SDK client |
| Backend integration | pytest + FastAPI TestClient | command → agent → post → review → approve → schedule → publish; security guards; legacy alias; cancel; profile loading |
| Frontend unit | Vitest | API client (envelopes, errors, timeout/network), reducer, agent detection |
| Frontend integration | Vitest + Testing Library | App renders, sends command, tracks task to completion; backend-down message |
| E2E (manual/scripted) | Playwright | Real backend + Vite dev server; real Docker stack via nginx |
| Static | ruff (new layers), tsc | |

All automated tests run offline in mock mode (`tests/conftest.py` forces
`MOCK_MODE=true`, `AI_PROVIDER=mock`).

## Results (2026-12-09, branch dev)
| Check | Result |
|---|---|
| `python -m pytest -q` (AMY-backend) | **37 passed** |
| `ruff check` on new/changed backend layers | **pass** |
| `npm run typecheck` | **pass** |
| `npm test` (Vitest) | **11 passed** |
| `npm run build` | **pass** |
| Playwright E2E vs dev servers (5173 → 8000) | **pass**: 2 commands, both reach "completed", 16 WS frames, 0 console errors |
| `docker compose build` + `up` | **pass** (built with sandbox CA injected only for verification); 3 containers healthy; non-root users confirmed |
| Playwright E2E vs Docker stack (:8080 via nginx incl. WS) | **pass**, 0 console errors |
| DB schema create + seed on PostgreSQL 16 | **pass** (without pgvector type) |
| Jenkinsfile | **not verified** (no Jenkins available) |
| Real AI providers (Claude/OpenAI/Gemini) | **not verified** (no keys); Claude request shape unit-tested with a fake client |

## Not covered yet
Real LinkedIn publishing, real AI calls, load tests, accessibility audit, mypy on whole backend (pre-existing errors).
