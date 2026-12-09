# AMY-frontend

The AMY command center: send typed or voice commands, watch which agent
works, and follow each task to completion through live WebSocket events and
polling.

## Setup

```bash
npm ci
cp .env.example .env.local     # optional
npm run dev                    # http://127.0.0.1:5173
```

The dev server proxies `/api` and `/ws` to `VITE_API_PROXY_TARGET`
(default `http://127.0.0.1:8000`), so start the backend first.

## Scripts

| Script | Does |
|---|---|
| `npm run dev` | Vite dev server |
| `npm run typecheck` | `tsc --noEmit` |
| `npm test` | Vitest (jsdom) |
| `npm run build` | typecheck + production build into `dist/` |

## Configuration (`VITE_*`, public)

| Variable | Default | Meaning |
|---|---|---|
| `VITE_API_BASE_URL` | `/api/v1` | REST base URL |
| `VITE_WS_URL` | page origin + `/ws` | live events |
| `VITE_REQUEST_TIMEOUT_MS` | `30000` | per-request timeout |
| `VITE_TASK_POLL_INTERVAL_MS` | `2000` | task status polling |
| `VITE_API_PROXY_TARGET` | `http://127.0.0.1:8000` | dev proxy target only |

Do not put secrets in `VITE_*` variables. They are compiled into the bundle.

## Structure

See `CLAUDE.md` and `../AMY-A&D/architecture/LLD/LLD.md` §2.
