# Migration Progress

Branch: `dev` (local; created from `main` @ `f44565d`). Legend: ✅ done & verified ·
🟡 done, not verified · ⏳ planned · ⛔ blocked

## Stages

| # | Stage | Status | Evidence |
|---|---|---|---|
| 1 | Repository audit | ✅ | `../research/INITIAL_REPOSITORY_AUDIT.md`, `../research/initial-audit/` |
| 2 | Migration plan + mapping | ✅ | `MIGRATION_MAPPING.md` |
| 3 | Folder restructure (`git mv`, history kept) | ✅ | 263 renames detected vs `main` |
| 4 | Backend layering (`core`, `api/v1`, `integrations`, `repositories`, `ai`) | ✅ | 37 tests pass; app imports |
| 5 | Provider-independent AI layer (Claude default, OpenAI, Gemini, Mock) | ✅ (mock/fake-client) · 🟡 live calls | unit tests incl. Claude request shape; no keys available |
| 5b | Bedrock provider | ⏳ | placeholder raises "not available yet" |
| 6 | Hardcoded data removed/externalized | ✅ | company profile → `config/company_profile.json`; env-based URLs |
| 7 | Bug fixes (S-1, TD-02/03/04/06/07/08/15/16/22/24/28/37/38, S-9) | ✅ | integration + unit tests |
| 8 | Frontend restructure, API client, WS, typed contracts | ✅ | tsc, 11 Vitest tests, build, Playwright E2E |
| 9 | Docker (non-root, health checks, compose) | ✅ | images built, stack healthy, E2E through nginx |
| 10 | Environments dev/stage/prod | ✅ (config validated) | `docker compose config` for all three |
| 11 | Jenkins pipeline | 🟡 | Jenkinsfile + scripts written, shell syntax checked; no Jenkins to run it |
| 12 | GitHub Actions | 🟡 | YAML valid; runs once pushed |
| 13 | HLD / LLD / ADRs / per-folder CLAUDE.md + README | ✅ | this folder |
| 14 | Local commit on `dev` | ✅ | single commit on top of `f44565d`; original commit untouched |
| 15 | Push `dev`, create `stage` and `prod` | ⛔ | GitHub not linked to this session (push refused) |
| 16 | Set `prod` as default branch | ⛔ | needs push + admin rights on the repository |
| 17 | Delete `main` | ⏳ needs explicit owner approval | only after 15–16 are verified |

## Remaining legacy items (intentionally not changed)
* Backend placeholder modules (`app/tools/*`, `app/security/*`, `app/voice/*`,
  `app/integrations/voice|wakeword`, `app/schemas/<domain>.py`, several
  `app/services/*_service.py`) — still one-line stubs; documented, not deleted,
  because the original author planned them.
* Unused frontend dependencies (`axios`, `framer-motion`, `lucide-react`) — kept pending owner decision.
* Legacy `/api` alias — remove after clients move to `/api/v1`.
* Pre-existing ruff/mypy findings in untouched modules.

## Log
* 2026-12-09 — Audit completed; restructure, AI layer, fixes, frontend, Docker,
  Jenkins, docs implemented on local `dev`. Push blocked (GitHub link missing).
* 2026-12-09 — Final checks before the commit: backend 37 tests + ruff OK; frontend
  typecheck, 11 tests and build OK; compose config OK for dev/stage/prod; 16 Mermaid
  diagrams render; shell scripts pass `bash -n`; staged-diff secret scan clean.
