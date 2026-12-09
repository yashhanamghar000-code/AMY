#!/usr/bin/env bash
# Wait until AMY answers healthy through the frontend proxy.
#   healthcheck.sh [base-url]   (default http://localhost:8080)
set -euo pipefail
BASE="${1:-http://localhost:8080}"

for attempt in $(seq 1 30); do
  if curl -fsS "$BASE/healthz" >/dev/null && \
     curl -fsS "$BASE/api/v1/health" | grep -q '"status":"healthy"'; then
    echo "AMY is healthy at $BASE"
    exit 0
  fi
  sleep 5
done

echo "AMY did not become healthy at $BASE" >&2
exit 1
