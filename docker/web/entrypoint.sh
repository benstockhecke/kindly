#!/bin/sh
# Collect static files before starting the web server. Migrations run in the
# separate "migrate" container with the owner role (ADR-0006).
# Other commands (pytest, manage.py ...) run unchanged.
set -eu

if [ "${1:-}" = "gunicorn" ]; then
    python manage.py collectstatic --noinput --clear --verbosity 0
fi

exec "$@"
