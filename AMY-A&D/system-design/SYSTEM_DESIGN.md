# System Design Notes

Complements the [HLD](../architecture/HLD/HLD.md) with runtime characteristics.

## Concurrency model
Single uvicorn process, asyncio. Each command spawns one `asyncio.Task`
(registered in `TaskManager` for cancellation). Agents await network I/O
(AI provider, LinkedIn). No worker queue: work is lost if the process restarts.

## Scaling limits (current)
* **One replica only**: state is in process memory and WebSocket broadcast is local.
* AI calls are the bottleneck (seconds to minutes). Timeouts: per request
  `AI_TIMEOUT_SECONDS` (default 180 s), outer budget × (retries+1).
* Scheduler uses `asyncio.sleep`; schedules are lost on restart.

## Path to horizontal scale
1. PostgreSQL store (shared state).
2. Durable job queue (e.g. Redis/RQ, Celery or a DB-backed queue) for agent runs and schedules.
3. Pub/sub (Redis or Postgres LISTEN/NOTIFY) for `/ws` fan-out across replicas.
4. Then run N backend replicas behind nginx.

## Failure handling
| Failure | Behaviour |
|---|---|
| AI provider timeout / 429 | SDK retries → manager retry with backoff → task FAILED with `AI_TIMEOUT` / `AI_RATE_LIMITED` |
| Missing key in real mode | `AI_NOT_CONFIGURED` (503) for that feature only; app keeps running |
| Model refusal | Claude server-side fallback (if enabled) → otherwise `AI_BAD_RESPONSE` |
| LinkedIn publish error | Post FAILED; schedule FAILED |
| WebSocket drop | Frontend reconnects with backoff; polling continues |
