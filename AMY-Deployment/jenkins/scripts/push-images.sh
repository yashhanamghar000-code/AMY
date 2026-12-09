#!/usr/bin/env bash
# Push images. REGISTRY_USER / REGISTRY_PASSWORD come from Jenkins credentials.
set -euo pipefail
TAG="${1:?image tag required}"
REGISTRY="${AMY_REGISTRY:?AMY_REGISTRY must be configured in Jenkins}"

echo "$REGISTRY_PASSWORD" | docker login "$REGISTRY" -u "$REGISTRY_USER" --password-stdin
docker push "$REGISTRY/amy-backend:$TAG"
docker push "$REGISTRY/amy-frontend:$TAG"
docker logout "$REGISTRY" >/dev/null
