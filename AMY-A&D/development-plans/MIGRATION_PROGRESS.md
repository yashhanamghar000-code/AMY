# Migration Progress

Branch: `dev` (on GitHub with `stage` and `prod`). Legend: ✅ done & verified ·
🟡 done, not verified · ⏳ planned · ⛔ blocked

## Stages

| # | Stage | Status | Evidence |
|---|---|---|---|
| 1 | Repository audit | ✅ | `../research/INITIAL_REPOSITORY_AUDIT.md`, `../research/initial-audit/` |
| 2 | Migration plan + mapping | ✅ | `MIGRATION_MAPPING.md` |
| 3 | Folder restructure (`git mv`, history kept) | ✅ | 263 renames detected vs `main` |
| 4 | Backend layering (`core`, `api/v1`, `integrations`, `repositories`, `ai`) | ✅ | 37 tests pass; app imports |
| 5 | Provider-independent AI layer (now: Ollama + ComfyUI default, Claude opt-in, Mock; OpenAI/Gemini removed — ADR-012) | ✅ (mock/fake servers) · 🟡 real inference | `LOCAL_AI_MIGRATION.md` |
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
| 15 | Push `dev`, create `stage` and `prod` | ✅ | pushed by the owner from their PC |
| 16 | Set `prod` as default branch | ⏳ | owner action in GitHub settings |
| 17 | Delete `main` | ⏳ needs explicit owner approval | only after 15–16 are verified |

## v0.3.0 — multi-company release

| # | Phase | Status | Evidence |
|---|---|---|---|
| 18 | Real storage: PostgreSQL/SQLite, `workspace_id` on all data, Alembic `0001` | ✅ | tests on SQLite + PostgreSQL 16; `alembic check` clean |
| 19 | Redis job queue + worker + persistent scheduler (atomic claim) | ✅ | fakeredis test; e2e with real Redis + separate worker |
| 20 | Accounts: sign-up/login, sessions, roles, invitations; Google sign-in | ✅ · 🟡 Google | tests; Google not verified (no client id) |
| 21 | CTons removed; onboarding; per-workspace LinkedIn (OAuth, encrypted tokens) | ✅ · 🟡 real OAuth | grep clean outside legacy docs; demo connection verified |
| 22 | Frontend: login, sign-up, invite, onboarding, posts, calendar, settings, workspace switcher | ✅ | typecheck, 19 tests, build, Playwright walkthrough |
| 23 | Plans, usage limits, Stripe, audit log, rate limits, S3 option, metrics | ✅ · 🟡 Stripe live, S3, SMTP | tests (webhook signature, 402, audit); live services not verified |
| 24 | Docker/compose: postgres, redis, backend (migrations), worker, frontend | ✅ config · 🟡 build | `docker compose config` ×3; no Docker daemon to build |

## v0.4.0 — local AI

| # | Phase | Status | Evidence |
|---|---|---|---|
| 25 | Ollama text provider, ComfyUI image provider, GPU manager; OpenAI/Gemini removed | ✅ fake servers · ✅ real run on RTX 4060 | unit tests; `scripts/check_local_ai.py` for the owner |
| 26 | Research engine (search, page extraction, SSRF guard, only fetched sources cited) | ✅ offline · 🟡 live web | unit tests |
| 27 | Posters: 4 layouts, 5 LinkedIn ratios, brand colours/logo, PNG/JPG/SVG, re-render | ✅ | unit + integration tests, visual check |
| 28 | Campaign task, model status API, logo upload; Create page, AI models settings, brand assets UI | ✅ | 139 backend tests, 36 frontend tests, build, Playwright walkthrough (mock) |
| 37 | Group I platform: versions for Instagram / X / Facebook (rule based: limits, X threads with links counted as 23, hashtags per network, links → "link in bio"; copy buttons + poster resized to 4:5 / 16:9 / 1:1 without replacing the LinkedIn poster; AMY does not publish there), mobile approve screen (sticky action row, back to list, scrolling nav), GPU-server hosting (`environments/gpu` compose overlay with Ollama + ComfyUI containers, ComfyUI Dockerfile, `docs/GPU_SERVER_HOSTING.md`) | ✅ mock · 🟡 GPU compose validated with `docker compose config` only, not started on a GPU server; nothing deployed | 230 backend tests, 73 frontend tests, build, Playwright (mock, iPhone 13) |
| 36 | Group H playground: speech bubbles with the agent's real progress message, confetti on a real `post.published`, daily standup card (`GET /standup`: summary of the last 24 h, what waits, today's posts, up to 5 suggested tasks), voice commands with optional local faster-whisper (`/voice/status`, `/voice/transcribe`), browser speech as fallback | ✅ mock · 🟡 faster-whisper not installed/verified here (tested with a fake model) | 225 backend tests, 71 frontend tests, build, Playwright (mock) |
| 35 | Group G team & business: comments on drafts (team + client), several brands per company (header `X-AMY-Brand`, brand picker, profile overrides, posts/tasks/recurring remember the brand), client approval link (no account, hashed token, expiry, one decision, mobile page), usage by month (posts, images, AI runs, GPU time) | ✅ mock · 🟡 GPU time and client e-mail not measured on real hardware/SMTP | 219 backend tests, 66 frontend tests, build, Playwright (mock, client page on iPhone 13) |
| 34 | Group F analytics from recorded results: Analytics page (totals, engagement rate, weekly engagement chart, posts table, posts waiting for results), "what works best" (8 dimensions, min. sample, ≥ 20 % call-outs), A/B poster tests (copy of A or two posts; 95 % two-proportion test with impressions, otherwise indicative) | ✅ mock · ⛔ LinkedIn analytics API not used (needs LinkedIn app review + analytics scopes): results are typed in | 215 backend tests, 60 frontend tests, build, Playwright (mock) |
| 33 | Group E research & intelligence: source quality score (date, text read, https, official domain, competitor site; demo data capped), research library (search, save, delete, write a post from a saved report), trend radar (`TREND_SCAN`: daily news for industry + pillars, ideas tied to a found article; chat + recurring), competitor watch (`COMPETITOR_WATCH`: public sites, baseline then only new headlines, weekly via recurring), Research page | ✅ mock · 🟡 live web search/fetch and real-model ideas/summaries not run | 209 backend tests, 58 frontend tests, build, Playwright (mock) |
| 32 | Group D planning: calendar autopilot (`CONTENT_PLAN`: posts + optional posters for planned dates, sent to REVIEW, never scheduled or published; also "plan 4 weeks of posts" in chat), content-pillar rotation, posting-time guidance only from results typed in for published posts (otherwise labelled general guidance), recurring tasks (daily/weekly/monthly, claimed once by the scheduler loop, publish/schedule commands refused), in-app notifications + optional approver e-mail | ✅ mock · 🟡 SMTP e-mail and real-model topic ideas not run live | 200 backend tests, 53 frontend tests, build, Playwright (mock) |
| 31 | Group C visuals: 6 templates (quote, key number, chart, event, hiring, launch) with brand-colour previews, charts/key numbers from figures found word for word in the research pages (own numbers labelled "your data"), photo upload as background (re-encoded, EXIF stripped), instant brand/photo posters without the GPU, "High quality" option (`sdxl_standard` + SDXL base 1.0), "Change the picture" img2img (`sdxl_img2img`, whole picture, no masks) | ✅ mock/fake servers · 🟡 quality model + img2img on the real GPU | 185 backend tests, 48 frontend tests, build, Playwright (mock) |
| 30 | Group B content: tone on generate + rewrite, 3 variations (short/story/list), 5 hook ideas, rule-based hashtag scores (no reach data), carousel PDF (5–8 branded 4:5 pages), repurpose an article (URL or text → drafts), brand-voice learning from 3–10 posts (proposal, saved only on "Save profile") | ✅ mock · 🟡 real model quality + live article fetch | 159 backend tests, 43 frontend tests, build, Playwright (mock) |
| 29 | Group A polish: bad-image guard (noise/black/blank → retry once, then clear error), campaign chat steps + poster preview, one-scene image briefs + 4 new styles + text stripped from briefs, "Edit poster" from Posts/chat (`GET /assets/{id}`), live "step x of y" image progress (ComfyUI websocket, best effort) | ✅ mock/fake servers · 🟡 websocket progress + new prompts on real GPU | 152 backend tests, 38 frontend tests, build, Playwright (mock) |

## Remaining legacy items (intentionally not changed)
* Backend placeholder modules (`app/tools/*`, `app/security/*`, `app/voice/*`,
  `app/integrations/voice|wakeword`, `app/schemas/<domain>.py`, several
  `app/services/*_service.py`) — still one-line stubs; documented, not deleted,
  because the original author planned them.
* Unused frontend dependencies (`axios`, `framer-motion`, `lucide-react`) — kept pending owner decision.
* Legacy `/api` alias — remove after clients move to `/api/v1`.
* `AMY-A&D/legacy/pgvector-schema/` — old single-company schema, archived.
* Pre-existing ruff/mypy findings in untouched modules.

## Log
* 2026-12-09 — Audit completed; restructure, AI layer, fixes, frontend, Docker,
  Jenkins, docs implemented on local `dev`. Push blocked (GitHub link missing).
* 2026-12-09 — Final checks before the commit: backend 37 tests + ruff OK; frontend
  typecheck, 11 tests and build OK; compose config OK for dev/stage/prod; 16 Mermaid
  diagrams render; shell scripts pass `bash -n`; staged-diff secret scan clean.
* 2026-12-10 — v0.3.0 multi-company release: database + workspaces, auth and
  roles, Redis worker, onboarding, new UI pages, plans/billing, docs (ADR-008…011).
  Backend 72 tests (SQLite + PostgreSQL), frontend 19 tests + build, Playwright walkthrough pass.
* 2026-12-10 — New "Studio" frontend design (chosen from three mockups): icon rail,
  Home bento (draft preview, agents, usage, conversation, week), split-screen sign-in,
  restyled posts/calendar/settings/onboarding. Frontend 23 tests + build, Playwright walkthrough pass.
* 2026-12-10 — "Pixel Playground" frontend: full-screen isometric canvas world with
  one pixel character for AMY, driven only by real task events and `GET /tasks`;
  top nav, floating agent/activity/console/inspect panels, zoom/pan, mobile bottom sheet.
  Backend unchanged. Frontend typecheck, 20 tests + build, Playwright desktop + mobile pass.
* 2026-12-11 — Playground becomes a top-down pixel office (owner's reference video):
  AMY as lead plus one pixel person per real backend agent and the scheduler, each driven
  only by its own events; day/night sky from the real clock, publishing screen, kanban
  board, inbox printer, team roster. Backend unchanged. Frontend typecheck, 27 tests +
  build, Playwright desktop + mobile walkthrough pass.
* 2026-12-11 — Local AI migration (ADR-012): Ollama (Qwen 3 8B) + ComfyUI
  (SDXL-Lightning), research engine, poster composer, campaign flow, Create page,
  model status. Backend 139 tests + ruff, frontend typecheck, 36 tests + build,
  compose config ×3, Playwright walkthrough in mock mode pass. Real inference not
  yet run (no GPU in the build container).
* 2026-12-11 — Real inference verified on the owner's RTX 4060 Laptop via
  `setup_local_ai.ps1`: content model 13.8 s (valid JSON), image 22.2 s incl. load.
* 2026-12-11 — Correction: the first image run (PyTorch cu126 swap on the old driver)
  produced noise; fixed by the NVIDIA driver update + ComfyUI's original cu130 PyTorch.
  Image output now verified visually. `setup_local_ai.ps1` no longer swaps PyTorch.
* 2026-12-12 — Group A (polish) implemented: image quality guard in the ComfyUI provider and
  the model check, campaign messages + poster preview in the Playground chat, better image
  prompts, Edit poster from Posts, live image steps. Backend 152 tests + ruff, frontend
  typecheck, 38 tests + build, Playwright (mock) pass. Not yet run on the real GPU.
* 2026-12-12 — Group B (content tools) implemented: `writing_service`, carousel renderer,
  repurpose + voice endpoints, Writing tools in the post editor, Repurpose panel, Learn our
  voice in company settings. Backend 159 tests + ruff, frontend typecheck, 43 tests + build,
  Playwright (mock) pass. Real-model output quality not yet checked on the GPU.
* 2026-12-12 — Group C (visuals) implemented: poster templates + gallery, research figures
  (`/creative/figures`, research now stores the page text it read), chart/stat/quote
  layouts, photo backgrounds, instant posters (`POST /creative/posters`), quality option,
  img2img edit task. Fixed: long words in headlines are no longer cut ("foreca…"); the
  font shrinks instead. Backend 185 tests + ruff, frontend typecheck, 48 tests + build,
  Playwright (mock) pass. The quality and img2img workflows are not yet run on the GPU.
* 2026-12-12 — Group D (planning) implemented: `planning_service`, `recurring_service`,
  `notification_service`, executor `CONTENT_PLAN` branch, `/calendar/autopilot|planned|pillars|best-times`,
  `/recurring`, `/notifications`, `/content/{id}/metrics`; Calendar planning panels,
  notifications bell, post results form. No migration (new record kinds; `due_at` now also
  mirrors `next_run_at` of recurring rules). No LinkedIn engagement API is used: results are
  typed in by the team. Backend 200 tests + ruff, frontend typecheck, 53 tests + build,
  Playwright (mock) pass.
* 2026-12-12 — Group E (research & intelligence) implemented: `research/quality.py`,
  `intelligence_service`, executor `TREND_SCAN` / `COMPETITOR_WATCH` branch, router patterns,
  recurring actions `trend_scan` / `competitor_watch`, `/research` library + `/research/trends`,
  `/competitors/watch*` + `/competitors/reports`, `research_id` on `/content/generate`;
  frontend Research page, quality badges on Create. No migration (new record kinds).
  Backend 209 tests + ruff, frontend typecheck, 58 tests + build, Playwright (mock) pass.
* 2026-12-12 — Group F (analytics) implemented: `analytics_service`, `/analytics/overview`,
  `/analytics/insights`, `/analytics/experiments`; content posts store `tone`; Analytics page.
  Only results typed in by the team are used — blocker: reading LinkedIn post analytics
  needs LinkedIn app review and analytics scopes. No migration (new record kind).
  Backend 215 tests + ruff, frontend typecheck, 60 tests + build, Playwright (mock) pass.
* 2026-12-12 — Group G (team & business) implemented: `/brands`, `/content/{id}/comments`,
  `/content/{id}/approval-links`, public `/public/approvals/{token}`, `/workspaces/current/usage/monthly`;
  brand context var through requests, jobs, tasks, recurring rules and posts; GPU time counted in
  `GPUManager.use`. Frontend: brand picker, Settings → Brands / Usage by month, comments and
  client-link panels on posts, public `/approve/:token` page (mobile first). Fixed during testing:
  a stored brand made pages remount after load (pages now wait for the brand list). No migration.
  Backend 219 tests + ruff, frontend typecheck, 66 tests + build, Playwright (mock) pass.
* 2026-12-12 — Group H (playground) implemented: `standup_service` + `GET /standup`,
  `integrations/voice/stt.py` (faster-whisper, optional, lazy, CPU by default) + `/voice/status`,
  `/voice/transcribe` (30 s / 5 MB, audio types checked, only the text length audited);
  frontend standup card (opens once a day), speech bubbles, `Celebration` confetti,
  `useVoiceInput` (server recording when available, browser speech otherwise). No migration.
  Backend 225 tests + ruff, frontend typecheck, 71 tests + build, Playwright (mock) pass.
* 2026-12-12 — Group I (platform) implemented: `adapt_service` + `/content/{id}/adaptations`
  and `/content/{id}/adaptations/{network}/poster` (PNG made on the fly with
  `image_service.poster_copy_png`, uses the post's brand; nothing stored); "Other networks" panel;
  mobile approve screen; GPU-server compose overlay + ComfyUI image + hosting guide (not deployed).
  `rerender_poster` split into helpers with unchanged behaviour. No migration.
  Backend 230 tests + ruff, frontend typecheck, 73 tests + build, compose config (5 variants), Playwright (mock) pass.
* 2026-12-13 — Poster pictures follow the topic (report: "Carbon CO2 coming soon" gave an unrelated
  image). Causes: the poster-copy prompt had an industry focus and a warehouse example, the topic was
  not sent, the mock brief used the brand's visual style, campaigns dropped `image_brief`, hex colours
  and "modern office" went to SDXL. Fixed in `content_service` / `image_prompt_builder` / executor /
  `layouts`; new "Describe the picture (optional)" field on Create. No migration.
  Backend 245 tests + ruff, frontend typecheck, 73 tests + build pass. Real models not run here (no GPU).
* 2026-12-13 — Follow-up (still no CO2 in the picture after the first fix): off-topic briefs are now
  replaced (not prefixed) by a concrete scene of the topic (`concrete_scene`), the brand `visual_style`
  is no longer added to SDXL prompts, the Create page shows "Picture asked for", and
  `scripts.check_local_ai --topic` prints brief, SDXL prompt and image path. Backend 248 tests + ruff,
  frontend typecheck, 73 tests + build, Playwright (mock) pass. Real models not run here (no GPU).
* 2026-12-13 — Public website + go-live setup. `AMY-frontend/website` (static, `npm run website:build` →
  `dist-website/`) for aamy.online: hero with the real pixel-office engine fed by a labelled demo replay,
  team, features, FAQ; Sign in / Get started → app.aamy.online. Engine option `moveCamera: false`.
  `environments/aamy/.env.example`, `scripts/windows/make_live_env.ps1`, `docs/GO_LIVE_AAMY_ONLINE.md`
  (Cloudflare Pages + Tunnel). Verified: frontend typecheck, 76 tests, both builds; production compose
  stack (mock models) behind Host app.aamy.online: signup/login, Secure session cookie, /auth/me,
  WebSocket 101 for the app origin and 403 for others. Not done here: DNS, Pages upload, tunnel (owner's accounts).
* 2026-12-13 — AWS hosting for app.aamy.online: `docs/AWS_EC2_HOSTING.md` (g6/g5 xlarge, Deep Learning
  Base GPU AMI, Elastic IP, Cloudflare DNS-only A record, deploy key), `scripts/aws/setup_server.sh`
  (GPU-in-Docker check, Compose plugin, Caddy) and `scripts/aws/make_env.sh` (random secrets, mode 600).
  Verified: `bash -n`, make_env output + GPU compose `config --quiet`. Not run on a real EC2 instance.
