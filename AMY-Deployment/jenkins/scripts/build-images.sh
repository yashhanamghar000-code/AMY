#!/usr/bin/env bash
# Build backend + frontend images tagged with the given tag.
set -euo pipefail
TAG="${1:?image tag required}"
REGISTRY="${AMY_REGISTRY:-local}"
cd "$(dirname "$0")/../../.."

docker build -f AMY-Deployment/docker/backend/Dockerfile  -t "$REGISTRY/amy-backend:$TAG"  .
docker build -f AMY-Deployment/docker/frontend/Dockerfile -t "$REGISTRY/amy-frontend:$TAG" .
