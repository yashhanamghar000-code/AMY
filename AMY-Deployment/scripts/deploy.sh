#!/usr/bin/env bash
# Deploy a tagged release to a host over SSH with docker compose.
#   deploy.sh <dev|stage|prod> <host> <image-tag> <env-file>
# The env file (secrets) is copied with mode 600 and never printed.
set -euo pipefail

ENVIRONMENT="${1:?environment required}"
HOST="${2:?host required}"
TAG="${3:?image tag required}"
ENV_FILE="${4:?env file required}"
REMOTE_DIR="${AMY_REMOTE_DIR:-/opt/amy}"
SSH_USER="${AMY_SSH_USER:-deploy}"

case "$ENVIRONMENT" in dev|stage|prod) ;; *) echo "unknown environment: $ENVIRONMENT" >&2; exit 2 ;; esac

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
TARGET="$SSH_USER@$HOST"

ssh "$TARGET" "mkdir -p '$REMOTE_DIR/docker' '$REMOTE_DIR/environments/$ENVIRONMENT'"
scp -q "$ROOT/AMY-Deployment/docker/docker-compose.yml" "$TARGET:$REMOTE_DIR/docker/docker-compose.yml"
scp -q "$ROOT/AMY-Deployment/environments/$ENVIRONMENT/docker-compose.override.yml" \
       "$TARGET:$REMOTE_DIR/environments/$ENVIRONMENT/docker-compose.override.yml"
scp -q "$ENV_FILE" "$TARGET:$REMOTE_DIR/docker/.env"
ssh "$TARGET" "chmod 600 '$REMOTE_DIR/docker/.env'"

ssh "$TARGET" "cd '$REMOTE_DIR' && \
  AMY_IMAGE_TAG='$TAG' AMY_REGISTRY='${AMY_REGISTRY:-local}' docker compose \
    -f docker/docker-compose.yml -f environments/$ENVIRONMENT/docker-compose.override.yml \
    pull backend frontend && \
  AMY_IMAGE_TAG='$TAG' AMY_REGISTRY='${AMY_REGISTRY:-local}' docker compose \
    -f docker/docker-compose.yml -f environments/$ENVIRONMENT/docker-compose.override.yml \
    up -d --no-build --remove-orphans"

"$ROOT/AMY-Deployment/scripts/healthcheck.sh" "http://$HOST:${AMY_HTTP_PORT:-8080}"
echo "Deployed $TAG to $ENVIRONMENT ($HOST)."
