#!/bin/sh
# Apply pending migrations once before starting the API workers. Running here
# (instead of per-worker at import time) avoids concurrent DDL races.
set -e

alembic upgrade head

exec "$@"
