#!/bin/sh
# Runs the design checks against a running stack (ADR-0110), like ci/a11y/run.sh.
# usage: run.sh <base url> <docker network>
# pypdf (BSD) reads the printed pages; it is installed in the throwaway Playwright container only.
set -eu
DIR=$(cd "$(dirname "$0")" && pwd)
docker run --rm -i --network "$2" mcr.microsoft.com/playwright/python:v1.65.2-jammy sh -c '
  set -e
  mkdir -p /tmp/design && cat > /tmp/design/check.py
  pip install -q --target /tmp/pw playwright==1.65.2 pypdf==6.1.1 >/dev/null 2>&1
  PYTHONPATH=/tmp/pw python3 /tmp/design/check.py "$0"
' "$1" < "$DIR/check.py"
