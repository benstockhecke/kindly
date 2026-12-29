# syntax=docker/dockerfile:1
# Image for the Django web process (and later the import worker).

# --- The app (ADR-0162): React, built with Vite; only its output goes into the image ---------------
FROM node:22.21.1-trixie-slim AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY shared/ /build/shared/
COPY frontend/ ./
RUN npm run build

# The checks of the app: contract, lint, tests, build. `docker build --target frontend-check` (CI).
FROM frontend AS frontend-check
# a script of the site the app's tests look at
COPY src/static/js/tour.js /build/src/static/js/tour.js
RUN npm run check

FROM python:3.13.18-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH

# uv installs exactly the versions pinned in uv.lock.
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv

# gettext: compile (and in development extract) translations.
# tesseract-ocr (Apache-2.0) with German: reads scanned laboratory reports in
# the worker (ADR-0044); called as a program, never in the web process.
RUN apt-get update \
    && apt-get install -y --no-install-recommends gettext tesseract-ocr tesseract-ocr-deu \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependencies first, so code changes do not invalidate this layer.
ARG INSTALL_DEV=false
COPY pyproject.toml uv.lock ./
RUN if [ "$INSTALL_DEV" = "true" ]; then uv sync --frozen --no-install-project; \
    else uv sync --frozen --no-install-project --no-dev; fi

COPY docker/web/entrypoint.sh docker/web/init_secrets.py /usr/local/bin/
# The compose files and deploy scripts of exactly this version (ADR-0072):
# a production host fetches them from the image it is about to run, so it
# needs nothing but the registry.
COPY compose.yaml compose.release.yaml /app/release/
COPY deploy/ /app/release/deploy/
# the Caddy configuration, for the tests of the maintenance mode (ADR-0146)
COPY docker/caddy/ /app/docker/caddy/
COPY src/ ./src/
COPY --from=frontend /build/src/static/app/ ./src/static/app/
COPY shared/ ./shared/
COPY tests/ ./tests/
COPY docs/recht/datenarten.md ./docs/recht/datenarten.md
COPY docs/zweckbestimmung.md ./docs/zweckbestimmung.md
COPY docs/adr/ ./docs/adr/
COPY docs/handbuch/ ./docs/handbuch/
RUN cd src && django-admin compilemessages

# Unprivileged runtime user; /srv/static is filled by collectstatic and
# served by Caddy from a shared volume; /srv/maintenance likewise (ADR-0146).
RUN useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin kindly \
    && mkdir -p /srv/static /srv/maintenance \
    && chown kindly /srv/static /srv/maintenance
USER kindly
WORKDIR /app/src

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "900", "--access-logfile", "-", "--access-logformat", "%(t)s \"%(m)s %(U)s\" %(s)s %(b)s %(M)sms", "--no-control-socket"]
