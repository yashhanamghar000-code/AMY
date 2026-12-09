#!/usr/bin/env bash
# Lightweight security gate:
#  1. refuse tracked .env files
#  2. scan the tree for obvious secret patterns
#  3. dependency audits (report-only until the baseline is clean)
set -euo pipefail
cd "$(dirname "$0")/../../.."

if git ls-files | grep -E '(^|/)\.env$' ; then
  echo "ERROR: a .env file is tracked by git." >&2
  exit 1
fi

# Patterns for common key formats; prints file:line only, never the value.
if git grep -nIE '(sk-ant-[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9]{32,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|-----BEGIN [A-Z ]*PRIVATE KEY-----)' -- . ':!*.lock' ':!*package-lock.json' | cut -d: -f1,2 ; then
  echo "ERROR: possible secret committed (locations above)." >&2
  exit 1
fi

docker run --rm -v "$PWD/AMY-backend:/src" -w /src python:3.12-slim bash -c \
  'pip install -q pip-audit && pip-audit -r requirements/base.txt' || echo "WARN: pip-audit reported issues"

docker run --rm -v "$PWD/AMY-frontend:/src" -w /src node:22-alpine \
  npm audit --omit=dev --audit-level=high || echo "WARN: npm audit reported issues"
