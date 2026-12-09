# ADR-004 — Custom request header + WebSocket origin check (interim)

**Status:** Accepted as interim control (2026-12-09)

## Context
Audit finding S-1 (P0): any website open in the operator's browser could
approve and publish posts via body-less cross-site POSTs, and read post IDs
from `/ws`. There is no authentication yet.

## Decision
* State-changing `/api*` requests must carry `X-AMY-Client`. Custom headers
  force a CORS preflight, which only allow-listed origins pass.
* `/ws` closes connections whose `Origin` is not in `CORS_ORIGINS`
  (non-browser clients without Origin are allowed).

## Consequences
+ Closes the verified cross-site chain with minimal code; frontend client sends the header.
− Not authentication: anyone who can reach the port with a non-browser client
  still has full access. Real auth (token/session) is required before any
  shared deployment (security/SECURITY.md).
