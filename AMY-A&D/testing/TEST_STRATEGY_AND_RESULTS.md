# Test Strategy and Results

## Strategy
| Level | Tooling | Scope |
|---|---|---|
| Backend unit | pytest | router, topic extraction, AI layer (mock, factory, manager, Claude with fake client) |
| Backend integration | pytest + TestClient | auth (sign-up, login, weak/duplicate, password change, tampered token, rate limit), command → post → edit → approve → publish/schedule, tenant isolation, roles, invitations, plan limits (402), LinkedIn demo connection, scheduler claims once, Stripe webhook signature, assets, WebSocket auth, Redis queue + worker (fakeredis) |
| Frontend | Vitest + Testing Library | API client (workspace header, 401 handling), reducer, routing, roles, calendar grid, App (login redirect, onboarding gate, command flow) |
| E2E | Playwright | Real API + separate worker + Redis + PostgreSQL + Vite |

Tests run offline in mock mode. Each backend test gets a fresh database
(SQLite file, or PostgreSQL when `AMY_TEST_DATABASE_URL` is set).

## Results (2026-12-10, branch dev)
| Check | Result |
|---|---|
| `python -m pytest -q` (SQLite) | **72 passed** |
| Same suite on PostgreSQL 16 | **pass** |
| `ruff check app tests scripts seed.py alembic` | **pass** |
| `alembic upgrade head` + `alembic check` (PostgreSQL, SQLite) | **pass**, no drift |
| `npm run typecheck`, `npm test` (19), `npm run build` | **pass** |
| Playwright walkthrough: sign-up → onboarding → command → LinkedIn (demo) → image → approve → publish → schedule → calendar → invite → second user joins as editor (no publish rights) → third company sees no data | **pass**, no page errors |
| Worker scheduler publishes a due post | **pass** |
| `docker compose config` dev/stage/prod | **pass** |
| Docker image build / compose up | **not run** in this session (no Docker daemon) |
| Real Claude, LinkedIn OAuth, Google, Stripe, SMTP, S3 | **not verified** (no keys) |
| Jenkinsfile | **not verified** (no Jenkins) |
