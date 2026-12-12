# AMY API Design (v1)

Base URL: `/api/v1` (legacy alias `/api`, hidden from OpenAPI — see ADR-003).
Interactive docs: `GET /docs` on the backend. Detailed request/response
examples from the audit: `../research/initial-audit/API_REFERENCE.md`
(paths there use the old `/api` prefix).

## Conventions

| Topic | Rule |
|---|---|
| Success | `200 {"success": true, "data": …}` |
| Errors (AMY) | `{"success": false, "error": {"code", "message", "details"}}` with HTTP status from the exception |
| Errors (FastAPI) | `{"detail": …}` (HTTPException / validation). The frontend client normalises both. Unifying on the AMY shape is planned. |
| Writes | Must send header `X-AMY-Client: <client-name>`, else `403 CLIENT_HEADER_REQUIRED` |
| IDs | UUID strings (research uses a nanosecond timestamp string) |
| Times | float epoch seconds; scheduling input is ISO-8601 (`scheduled_at`) |
| AI errors | `AI_NOT_CONFIGURED` 503 · `AI_TIMEOUT` 504 · `AI_RATE_LIMITED` 429 · `AI_BAD_RESPONSE` 502 · `AI_PROVIDER_ERROR` 502 — never name the vendor |

## Authentication and workspace (v0.3.0)

| Topic | Rule |
|---|---|
| Session | HttpOnly cookie `amy_session` set by sign-up/login (or `Authorization: Bearer <token>`); 401 `UNAUTHENTICATED` without it |
| Workspace | `X-AMY-Workspace: <id>` (GET may use `?workspace=`); default = user's first workspace; non-member → 403 |
| Roles | 403 `FORBIDDEN` when the role lacks the capability (see ADR-009) |
| Plan limits | 402 `USAGE_LIMIT_REACHED` with `details.metric/limit/plan` |
| Rate limits | 429 on auth and agent-run endpoints |

## Endpoints

| Method | Path | Purpose | Capability |
|---|---|---|---|
| GET | `/auth/config` | sign-up allowed, Google enabled, mock mode | public |
| POST | `/auth/signup`, `/auth/login`, `/auth/logout` | account + session | public |
| GET | `/auth/me` | user + workspaces (with role, plan, onboarding state) | signed in |
| PUT | `/auth/password` | change password (signs out other sessions) | signed in |
| GET | `/auth/google/start`, `/auth/google/callback` | Google sign-in (when configured) | public |
| GET/POST | `/workspaces` | list / create company workspace (plan limit) | signed in |
| GET/PATCH | `/workspaces/current` | read / rename | read / manage_profile |
| GET/PUT | `/workspaces/current/profile` | company profile + missing onboarding fields | read / manage_profile |
| POST | `/workspaces/current/onboarding/complete` | requires company_name, industry, description, target_audience, brand_voice | manage_profile |
| GET | `/workspaces/current/members` | members | read |
| PATCH/DELETE | `/workspaces/current/members/{user_id}` | change role / remove (self = leave) | manage_members |
| GET/POST | `/workspaces/current/invitations` | list / invite (returns `invite_link`) | manage_members |
| DELETE | `/workspaces/current/invitations/{id}` | revoke | manage_members |
| GET | `/workspaces/current/usage` | plan, period, usage meters | read |
| GET | `/workspaces/current/audit-log` | latest 100 actions | view_audit_log |
| GET/POST | `/invitations/{token}`, `/invitations/{token}/accept` | preview (public) / accept (signed in, e-mail must match) | — |
| GET | `/billing/plans` | plans, billing enabled, dev switch | public |
| POST | `/billing/checkout`, `/billing/portal` | Stripe URLs | manage_billing |
| POST | `/billing/webhook` | Stripe signed webhook | Stripe signature |
| POST | `/billing/dev/set-plan` | local development only | manage_billing |
| GET | `/health`, `/settings`, `/agents` | health (DB, queue), settings, agent registry | public / read |
| POST | `/amy/command` | `{message}` (≤2000 chars) → task | run_agents |
| GET | `/tasks`, `/tasks/{id}` · POST `/tasks/{id}/cancel` | tasks of the workspace | read / run_agents |
| GET | `/research`, `/competitors`, `/keywords`, `/memory` | stored agent results | read |
| GET | `/content?status=`, `/content/{id}` | posts | read |
| POST | `/content/generate` | `{topic}` or `{research_id}` (reuse a saved report; topic defaults to its topic) → content task | run_agents |
| PATCH/DELETE | `/content/{id}` | edit (back to DRAFT) / delete | edit_posts |
| POST | `/content/{id}/review` | DRAFT → REVIEW | edit_posts |
| POST | `/content/{id}/approve`, `/content/{id}/reject` | approve / request changes (→ DRAFT with note) | approve_posts |
| GET/POST | `/creative`, `/creative/generate` | assets / `{post_id}` → image task | read / run_agents |
| GET | `/creative/options` | ratios, layouts, styles, templates, backgrounds (ai/brand/photo), qualities (fast/high); no model names | read |
| GET | `/creative/templates/{id}/preview` | 360 px PNG of the template in the workspace's colours | read |
| GET | `/creative/figures?post_id=` | numbers found word for word in the research pages behind the post (value, sentence, source URL) or a note when there is no research text | read |
| POST | `/creative/photos` (multipart `file`, `?post_id=`) | photo background (JPG/PNG/WebP ≤ 8 MB, ≥ 300 px, re-encoded) | edit_posts |
| POST | `/creative/posters` `{post_id, template?, background: brand\|photo, background_asset_id?, badge?, source?, chart?[≤6], chart_unit?, …}` | poster made right away, no image model | edit_posts |
| POST | `/creative/posters/{id}/edit` `{instruction, strength 0.3-0.8}` | img2img task: new picture, same texts (400 for brand-colour posters) | run_agents |
| GET | `/content/tools/options` | tones and variation styles | read |
| POST | `/content/{id}/variations` `{tone?}` | 3 rewrites (short, story, list); not saved | run_agents |
| POST | `/content/{id}/rewrite` `{tone}` | the post in another tone; not saved | run_agents |
| POST | `/content/{id}/hooks` | 5 alternative first lines | run_agents |
| POST | `/content/{id}/hashtags/score` `{tags?}` | rule-based scores + reasons + ideas (no AI, no reach data) | read |
| POST | `/content/{id}/carousel` `{slides: 5-8}` | carousel asset (PDF + PNG pages, `?page=n` preview) | run_agents |
| POST | `/content/repurpose` `{url | text, count}` | 1–5 new DRAFT posts from an article (SSRF-guarded fetch) | run_agents |
| POST | `/workspaces/current/profile/voice` `{samples[3-10]}` | voice proposal (summary, do/don't, phrases from the samples, measured stats); nothing saved | manage_profile |
| GET | `/assets/{id}` | asset details for the editor (type, size, poster text, format names; no storage keys or prompts) | read |
| GET | `/assets/{id}/file?format=png\|jpg\|svg\|pdf&page=n` | file bytes (sandbox CSP) | read |
| GET | `/linkedin/status` · POST `/linkedin/connect` · DELETE `/linkedin/connection` | per-workspace connection (OAuth or demo) | read / manage_linkedin |
| GET | `/linkedin/oauth/callback` | LinkedIn redirect (signed state) | — |
| POST | `/linkedin/publish/{post_id}` | publish an APPROVED post | publish_posts |
| GET | `/calendar` · POST `/calendar/schedule`, `/calendar/{id}/cancel` | scheduling | read / publish_posts |
| POST | `/calendar/autopilot` `{weeks 1-8, weekdays[], time, timezone, with_posters, background: brand\|ai, tone?}` | `CONTENT_PLAN` task: drafts (+ posters) for planned dates → REVIEW; charges one AI run per post; never schedules/publishes | run_agents |
| GET | `/calendar/planned` | planned, not yet published posts (title, status, pillar, planned_at) | read |
| GET | `/calendar/pillars` | posts per content pillar (recent 40) + next pillars in the rotation | read |
| GET | `/calendar/best-times?timezone=` | `basis: your_data` (≥ 5 published posts with recorded results) or `general` with a labelled note; posting history | read |
| POST | `/content/{id}/metrics` `{reactions, comments, reposts, impressions?}` | results typed in for a PUBLISHED post | edit_posts |
| GET/POST | `/recurring` · PATCH/DELETE `/recurring/{id}` · POST `/recurring/{id}/run` | recurring command, weekly plan, trend radar or competitor watch (daily/weekly/monthly, time zone); publish/schedule commands refused | read / run_agents |
| GET | `/research?q=&saved=` · GET/PATCH/DELETE `/research/{id}` | research library: summaries (sources, high-quality sources, posts using it); detail with source `quality` {score, label, reasons}; PATCH `{saved, title}` | read / edit_posts |
| POST/GET | `/research/trends` | trend radar task (`TREND_SCAN`: news for industry + pillars, post ideas tied to a found article) / last 10 scans | run_agents / read |
| GET/POST | `/competitors/watch` · DELETE `/competitors/watch/{id}` · POST `/competitors/watch/check` · GET `/competitors/reports` | watched public sites (max 10, SSRF-checked); check → `COMPETITOR_WATCH` task; first check is a baseline, later checks report only new headlines | read / run_agents |
| GET | `/analytics/overview?timezone=` · `/analytics/insights?timezone=` | dashboard (totals, rate from posts with impressions, 12 weekly buckets, posts table) and "what works best" (groups by pillar, type, tone, poster layout, length, hashtags, hook, weekday; ≥ 5 measured posts, groups ≥ 2 posts, call-outs ≥ 20 % above average) — only results typed in by the team | read |
| GET/POST | `/analytics/experiments` · DELETE `/analytics/experiments/{id}` | A/B poster tests `{post_a, post_b?}` (no B → DRAFT copy of A without picture, `variant_of`); verdict `waiting / winner (two-proportion test, 95 %) / leaning (no impressions, indicative) / too_close / missing` | read / edit_posts |
| GET/POST · PATCH/DELETE | `/brands` · `/brands/{id}` | agencies: brands inside a workspace (max 10), each overriding profile fields; selected per request with header `X-AMY-Brand` (unknown ids ignored); tasks, recurring rules and posts store `brand_id`; `GET /content?brand=` filters | read / manage_profile |
| GET/POST | `/content/{id}/comments` · POST `.../comments/{cid}/resolve` · DELETE `.../comments/{cid}` | review thread per post (`source` team/client); delete by the author or an admin; `comment.added` notification | read / edit_posts (resolve) |
| GET/POST · DELETE | `/content/{id}/approval-links` · `/content/{id}/approval-links/{lid}` | client approval link (1–30 days, max 5 open per post); token `<id>.<secret>` returned once as `path`, only a SHA-256 of the secret stored; moves a DRAFT to REVIEW | approve_posts |
| GET/POST | `/public/approvals/{token}` · GET `/public/approvals/{token}/poster` | **no account**, rate limited per IP: one post (text + poster), one decision `{decision: approve\|changes, name, comment}` (claimed with a conditional update); notifies approvers | public |
| GET | `/content/{id}/adaptations` | versions for Instagram / X / Facebook `{versions: [{platform, label, text, parts, length, limit, ratio, notes}], has_poster, note}`; rule based, nothing stored or published | read |
| GET | `/content/{id}/adaptations/{instagram\|x\|facebook}/poster` | PNG download of the post's poster at 4:5 / 16:9 / 1:1 (the post keeps its poster); `NO_POSTER` without one; accepts `?workspace=` for links | read |
| GET | `/standup?timezone=` | daily standup from real records: summary, done (24 h), waiting, today's scheduled posts, ≤ 5 suggestions `{id, text, command, link}` | read |
| GET | `/voice/status` | `{enabled, method: server\|browser, max_seconds}` (no model details) | read |
| POST | `/voice/transcribe` (multipart `file`, webm/ogg/wav/mp3/m4a, ≤ 5 MB) | local speech-to-text → `{text}`; `VOICE_UNAVAILABLE` when no local model (use the browser), `BAD_AUDIO`, `AUDIO_TOO_LARGE` | run_agents |
| GET | `/workspaces/current/usage/monthly?months=` | posts written, images made, AI runs, scheduled posts, GPU seconds (text/images) per month | read |
| GET | `/notifications` · POST `/notifications/{id}/read`, `/notifications/read-all` | items visible to the member's role + unread count (per-user read state) | read |
| GET | `/analytics` | counts per workspace | read |
| GET | `/metrics` (no prefix) | Prometheus metrics | internal |
| WS | `/ws?workspace=<id>` | events of that workspace only; session + membership required | read |

## Planned changes (v1-compatible)
1. One error shape for all errors.
2. Remove the hidden `/api` alias.
