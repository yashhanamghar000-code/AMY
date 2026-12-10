# ADR-010 — Redis job queue and worker processes

**Status:** Accepted (2026-12-10)

## Context
Agents run for seconds to minutes. Running them inside the API process ties
throughput to the web server and loses jobs on restart; an in-process
scheduler would publish twice with several API replicas.

## Decision
* `QUEUE_BACKEND=inprocess` (local dev, single process) or `redis`.
* With Redis, the API pushes jobs to the `amy:jobs` list; `python -m app.worker`
  processes consume them with bounded concurrency. Cancellation via pub/sub
  `amy:cancel`. Live events go through pub/sub `amy:events` and every API
  instance relays them to its WebSocket clients of that workspace.
* The scheduler runs in the worker (or in the API in in-process mode). Due posts
  are **claimed atomically** (`SCHEDULED → PUBLISHING` conditional update), so
  several workers never publish the same post twice.

## Consequences
+ API and workers scale independently (`docker compose up --scale worker=N`).
− Redis is a required service in Docker/stage/prod.
