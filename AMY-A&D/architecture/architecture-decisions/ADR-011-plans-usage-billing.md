# ADR-011 — Plans, usage limits and Stripe billing

**Status:** Accepted (2026-12-10)

## Decision
* Plans `free`, `pro`, `agency` (code in `app/billing/plans.py`) limit AI runs
  per month, members, owned workspaces and scheduled posts.
* Usage is counted per workspace and month in `usage_counters` with an atomic
  guarded update; over-limit requests get HTTP 402 `USAGE_LIMIT_REACHED`.
* Stripe Checkout + Customer Portal through Stripe's REST API (no SDK);
  the signed webhook (`t=…,v1=…`, 5-minute tolerance) is the source of truth for
  the plan. Billing is off unless `STRIPE_SECRET_KEY` is set and mock mode is off;
  in local development owners can switch plans without payment.

## Consequences
+ Clear upgrade path for paying customers; limits protect AI spend.
− Prices live in Stripe (price ids in env); live Stripe flow is not verified yet.
