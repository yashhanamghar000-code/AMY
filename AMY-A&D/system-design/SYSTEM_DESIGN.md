# System Design Notes

Complements the [HLD](../architecture/HLD/HLD.md) with runtime characteristics.

## Concurrency model (v0.3.0)
* **API** (uvicorn, asyncio, stateless): authenticates, checks limits, stores the
  task, enqueues a job, returns `task_id`.
* **Worker** (`python -m app.worker`): pops jobs from Redis (`amy:jobs`), runs up
  to `WORKER_CONCURRENCY` jobs concurrently, binds the job's workspace, runs agents.
  Also runs the scheduler loop (every `SCHEDULER_POLL_SECONDS`).
* **Events**: workers publish to Redis `amy:events`; every API instance relays
  them to its WebSocket clients of that workspace.
* Local dev: `QUEUE_BACKEND=inprocess` keeps everything in the API process.

## Scaling
* API and worker replicas scale independently; all state is in PostgreSQL/Redis.
* Scheduled posts are claimed with a conditional update, so N workers never
  double-publish.
* Generated images can live in S3 (`STORAGE_BACKEND=s3`) so any replica can serve them.
* Limits: AI calls remain the bottleneck; plan limits cap spend per workspace.
* A job lost by a crashed worker leaves its task `QUEUED/RUNNING` (no automatic
  retry yet); the user can run the command again.

## Failure handling
| Failure | Behaviour |
|---|---|
| AI provider timeout / 429 | SDK retries → manager retry with backoff → task FAILED with `AI_TIMEOUT` / `AI_RATE_LIMITED` |
| Missing key in real mode | `AI_NOT_CONFIGURED` (503) for that feature only; app keeps running |
| Model refusal | Claude server-side fallback (if enabled) → otherwise `AI_BAD_RESPONSE` |
| LinkedIn publish error | Post back to APPROVED with `publish_error`; schedule FAILED |
| WebSocket drop | Frontend reconnects with backoff; polling continues |
