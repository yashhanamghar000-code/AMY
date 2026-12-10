# ADR-009 — Accounts, sessions and roles

**Status:** Accepted (2026-12-10). Replaces the interim control of
[ADR-004](ADR-004-csrf-header-and-ws-origin.md) as the main access control
(the `X-AMY-Client` header and WebSocket origin check stay as CSRF defence).

## Decision
* E-mail + password accounts (scrypt hashes, stdlib) and optional Google sign-in (OIDC code flow).
* Sessions are signed JWTs (HS256, `SECRET_KEY`) in an **HttpOnly, SameSite=Lax**
  cookie; `Authorization: Bearer` is accepted for API clients and tests.
  `session_version` on the user revokes all sessions on password change.
* The workspace is chosen per request with `X-AMY-Workspace` (or `?workspace=`
  for GET, for `<img>` tags); membership is always checked.
* Roles `owner > admin > editor > viewer` with a capability map
  (`run_agents`, `edit_posts`, `approve_posts`, `publish_posts`,
  `manage_linkedin`, `manage_profile`, `manage_members`, `view_audit_log`,
  `manage_billing`). The last owner cannot leave or be demoted.
* Invitations: random token (only its hash stored), 7-day expiry, must be
  accepted by the invited e-mail.
* LinkedIn tokens are stored per workspace, encrypted with Fernet.
* Rate limits on sign-in/sign-up and commands (Redis or in-memory).

## Consequences
+ Safe to expose to many companies; actions are audited per workspace.
− `SECRET_KEY` becomes critical: required (32+ chars) outside development.
