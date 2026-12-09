# Security Status

Baseline: [`../research/initial-audit/SECURITY_AUDIT.md`](../research/initial-audit/SECURITY_AUDIT.md) (S-1 … S-11).

| ID | Finding | Status (dev branch) |
|---|---|---|
| S-1 | Cross-site approve/publish via simple POSTs + open `/ws` | **Fixed**: `X-AMY-Client` header required on writes; `/ws` origin allow-list (integration-tested) |
| S-2 | No authentication | **Open** — required before any shared/stage/prod exposure. Plan: API token or session login, per-user audit log |
| S-3 | Prompt injection into published posts | Open — mitigated by mandatory human approval (now not bypassable cross-site) |
| S-4 | No rate limiting / cost control | Open — plan: per-IP limits in nginx + concurrent-task cap |
| S-5 | LinkedIn token storage | Open — env only; encrypt before DB storage |
| S-6 | Unbounded inputs | Open — plan: Pydantic models with `max_length`; nginx `client_max_body_size 10m` added |
| S-7 | Absolute file paths returned | Open |
| S-8 | Default DB credentials, Postgres on 0.0.0.0 | Mitigated: compose reads `POSTGRES_PASSWORD`; Postgres no longer published |
| S-9 | `debug=True` default | **Fixed** (`DEBUG=false`) |
| S-10 | WS broadcasts all tasks to all clients | Partially mitigated (origin check); per-user scoping needs auth |
| S-11 | Provider error text stored in tasks | **Improved**: AI errors are generic and vendor-neutral |

## Secret handling rules
* Keys only in backend env (`AMY-backend/.env`, Docker env, Jenkins secret files). Never in `VITE_*`.
* `.env` files are ignored by Git; templates contain placeholders only.
* Docker images contain no secrets (verified with `docker image inspect`).
* Jenkinsfile references credential IDs only; `security-scan.sh` blocks tracked `.env` files and common key patterns.
* AI layer never logs prompts, responses or keys (metadata only).

## Container hardening
Backend runs as uid 10001, frontend as uid 101 (nginx-unprivileged); nginx adds
`X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, hides version.
