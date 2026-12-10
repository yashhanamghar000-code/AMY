#!/bin/sh
# AMY backend entrypoint.
# RUN_MIGRATIONS=true -> apply database migrations before starting
# (set it on the API service only, never on several services at once).
set -eu

if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
  echo "Applying database migrations..."
  alembic upgrade head
fi

exec "$@"
