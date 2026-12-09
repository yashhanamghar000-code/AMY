#!/usr/bin/env bash
# Build and start the full stack locally (mock mode unless your .env says otherwise).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
docker compose -f "$ROOT/AMY-Deployment/docker/docker-compose.yml" up --build -d
"$ROOT/AMY-Deployment/scripts/healthcheck.sh"
