# Project Overview — CTons AMY (AMY LinkedIn Manager)

*Source of truth: code at commit `f44565d`. Audit date 2026-12-09.*

## What the application is

CTons AMY is a **local, single-operator "AI command center"** for **CTons Solutions**, a
technology company (profile hardcoded in `backend/app/services/in_memory_store.py:36-91`).
The operator types (or speaks, via the browser's Web Speech API) a natural-language
command such as *"Research AI agent trends"* or *"Create a LinkedIn post about AI agents"*.
AMY classifies the command into an **intent**, runs the matching **AI agent** in the
background, and stores the result. Generated LinkedIn posts go through a **human approval**
step before they can be **published** to LinkedIn or **scheduled**.

The README (`README.md:38-39`) states *"No application functionality has been implemented
yet"* — this is **out of date**. A working mock-mode backend and a single-page dashboard exist.

## Problem it solves

Producing consistent, on-brand B2B LinkedIn content requires research, competitor awareness,
keyword/hashtag selection, copywriting, visuals and a publishing cadence. AMY aims to automate
each step with specialised agents while keeping a human approval gate before anything is posted.

## Users and roles

| Role | Evidence | Status |
|---|---|---|
| Single local operator | No auth; app binds to `127.0.0.1`; brand profile is a singleton | Implicit, only "role" |
| User accounts / RBAC | `models/user.py`, `models/audit_log.py`, placeholder `security/*` | **Not implemented** |

## Major modules

| Module | Purpose | State |
|---|---|---|
| AMY command pipeline | NL command → intent → agent → task | Working (mock), with routing bugs |
| Research agent | Topic research report with trends/findings/sources | Working (mock); real mode uses OpenAI + web_search |
| Competitor agent | Competitor content-pattern analysis | Runs; **results not retrievable** except in task result |
| Keyword agent | Keywords + hashtags | Runs; **results not retrievable** except in task result |
| Content agent | Drafts one LinkedIn post using brand profile + memory + latest research | Working (mock returns identical post) |
| Creative agent | Visual concept + image (mock SVG / OpenAI image) | Working (mock) |
| Approval workflow | DRAFT → REVIEW → APPROVED (reject exists, no route) | Working |
| LinkedIn agent | Publish approved post (text only) | Working via direct route (mock); NL route broken |
| Scheduler | Publish at a time (in-process asyncio) | **Broken** — always fails |
| Memory | Stores "past_post" notes; keyword search | Working (in-memory) |
| Analytics agent | Performance analysis | Placeholder |
| Voice / wake word (server) | STT/TTS/wake word | Placeholder; browser speech recognition only |
| Database (PostgreSQL+pgvector) | Persistent storage | Models exist but **unimportable / unused** |

## Primary workflows

1. **Command workflow** — UI textarea/mic/quick button → `POST /api/amy/command` →
   `CommandRouter.classify` → `TaskManager.create_task` → `TaskExecutor.execute` (background)
   → agent `run()` → `store` → WebSocket events.
2. **Content lifecycle** — Content agent saves post `DRAFT` → `POST /api/content/{id}/review`
   → `POST /api/content/{id}/approve` → `POST /api/linkedin/publish/{id}` → `PUBLISHED` with
   `linkedin_post_id`. (Steps 2–4 are API-only; no UI.)
3. **Creative workflow** — `POST /api/creative/generate {post_id}` → asset file under
   `storage/generated/images/` + asset record.
4. **Scheduling** — `POST /api/calendar/schedule {post_id, scheduled_at}` → asyncio sleep →
   LinkedIn agent (currently fails, see TECHNICAL_DEBT.md TD-02).

## Data collected / generated

- **Input:** command text, topics, post IDs, schedule times. Nothing personal; no accounts.
- **Generated:** tasks, research reports, posts, image assets (files on disk), memory notes,
  scheduled-post records, publish attempts. All except image files are **in memory only**.
- **External:** in real mode, prompts (including company profile and research) are sent to
  OpenAI; post text is sent to LinkedIn.

## What happens behind the scenes (example)

"Create a LinkedIn post about AI agents":
1. `CommandRouter` matches `\bcreate .*post\b` → `CONTENT_GENERATION` (`orchestrator/router.py:35`).
2. A task is stored with status `CREATED`; WS `task.created` is broadcast; HTTP returns
   `{task_id, intent, status:"QUEUED"}` immediately.
3. Executor sets `RUNNING`, emits `task.started`, `agent.started`, `agent.progress`.
4. `ContentAgent` loads brand profile, searches memory, takes the latest research report,
   then (mock) builds a fixed post or (real) calls OpenAI Responses with a strict JSON schema.
5. Post saved with `status:"DRAFT"`; a memory note is saved; task `COMPLETED` with result;
   WS `agent.completed` and `task.completed` are broadcast.

See `docs/ARCHITECTURE.md` for diagrams and `docs/PROJECT_STATUS.md` for current state.
