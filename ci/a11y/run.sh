#!/bin/sh
# Runs the accessibility check against a running stack (ADR-0071).
# usage: run.sh <base url> <docker network>
# Everything happens in the Playwright container (in CI the docker host is another machine, so no bind
# mounts): the script comes in on stdin; axe-core (MPL-2.0) is fetched at a pinned version and checked
# against its npm checksum before use.
set -eu
DIR=$(cd "$(dirname "$0")" && pwd)
docker run --rm -i --network "$2" -e BASE="$1" mcr.microsoft.com/playwright/python:v1.65.2-jammy sh -c '
  set -e
  mkdir -p /tmp/a11y && cat > /tmp/a11y/audit.py
  python3 - <<PY
import base64, hashlib, io, tarfile, urllib.request
VERSION, SHA512 = "4.14.1", "FHfa+lmNjQZfJz1q8wKqIDwC6DExcHt/pkjNQb09a3NPjCKg2rhu5qb2S4r76ASyFNNtuFooJpZe37OgudVGtQ=="
data = urllib.request.urlopen(f"https://registry.npmjs.org/axe-core/-/axe-core-{VERSION}.tgz").read()
assert base64.b64encode(hashlib.sha512(data).digest()).decode() == SHA512, "axe-core checksum mismatch"
with tarfile.open(fileobj=io.BytesIO(data)) as archive:
    open("/tmp/a11y/axe.min.js", "wb").write(archive.extractfile("package/axe.min.js").read())
PY
  pip install -q --target /tmp/pw playwright==1.65.2 >/dev/null 2>&1
  PYTHONPATH=/tmp/pw python3 /tmp/a11y/audit.py "$BASE"
' < "$DIR/audit.py"
