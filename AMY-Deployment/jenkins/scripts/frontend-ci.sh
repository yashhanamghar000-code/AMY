#!/usr/bin/env bash
# Frontend quality gate: install, typecheck, unit tests, production build.
set -euo pipefail
cd "$(dirname "$0")/../../.."

docker run --rm -v "$PWD/AMY-frontend:/src" -w /src node:22-alpine sh -euc '
  npm ci
  npm run typecheck
  npm test
  npm run build
'
