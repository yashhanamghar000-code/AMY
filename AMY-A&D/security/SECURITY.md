# Security Status

Baseline: [`../research/initial-audit/SECURITY_AUDIT.md`](../research/initial-audit/SECURITY_AUDIT.md) (S-1 … S-11).

| ID | Finding | Status (dev, v0.3.0) |
|---|---|---|
| S-1 | Cross-site approve/publish + open `/ws` | **Fixed**: `X-AMY-Client` header on writes, SameSite=Lax cookie, `/ws` origin allow-list + session + membership |
| S-2 | No authentication | **Fixed**: accounts, HttpOnly JWT sessions, roles, invitations (ADR-009); tested |
| S-3 | Prompt injection into published posts | Mitigated by mandatory approval by an admin |
| S-4 | No rate limiting / cost control | **Fixed**: rate limits on auth and agent runs; plan limits on AI runs (402) |
| S-5 | LinkedIn token storage | **Fixed**: per-workspace tokens encrypted with Fernet |
| S-6 | Unbounded inputs | **Improved**: Pydantic models with `max_length` on commands, posts, profiles |
| S-7 | Absolute file paths returned | **Fixed**: images served via `/assets/{id}/file` (membership checked, sandbox CSP) |
| S-8 | Default DB credentials | Mitigated: compose reads `POSTGRES_PASSWORD`; Postgres/Redis not published |
| S-9 | `debug=True` default | **Fixed** |
| S-10 | WS broadcasts to all clients | **Fixed**: events go only to members of the workspace |
| S-11 | Provider error text in tasks | **Improved**: generic, vendor-neutral messages |

New controls in v0.3.0: tenant isolation tests, audit log, password change
revokes sessions, invitation tokens stored as hashes, Stripe webhook signature
check (5-minute tolerance), `SECRET_KEY` required (32+ chars) outside development.

## Secret handling rules
* Keys only in backend env (`AMY-backend/.env`, Docker env, Jenkins secret files). Never in `VITE_*`.
* `.env` files are ignored by Git; templates contain placeholders only.
* Docker images contain no secrets; Jenkinsfile references credential IDs only.
* AI layer never logs prompts, responses or keys.

## Container hardening
Backend/worker run as uid 10001, frontend as uid 101 (nginx-unprivileged);
nginx adds security headers and hides its version.
