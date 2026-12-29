"""
Writing the operations log (ADR-0148, ``core.OpsEvent``): what ran, how it ended, how long it took. In core, so
that every app and both processes (web, worker) can write it. Never breaks what it logs; never takes a person,
an address or a text - only names fixed by kindly and the class name of an error.
"""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager

logger = logging.getLogger("kindly.oplog")
OK, FAILED, LATER = "ok", "failed", "later"


def record(
    kind: str,
    name: str = "",
    status: str = OK,
    *,
    duration_ms: int | None = None,
    count: int | None = None,
    code: str = "",
) -> None:
    from django.db import DatabaseError, transaction

    from .models import OpsEvent

    try:
        with transaction.atomic(using="data"):
            OpsEvent.objects.create(
                kind=kind[:12],
                name=(name or "")[:80],
                status=status[:12],
                duration_ms=None if duration_ms is None else max(0, int(duration_ms)),
                count=None if count is None else max(0, int(count)),
                code=(code or "")[:80],
            )
    except (DatabaseError, ValueError, TypeError):
        logger.warning("operations log not written: %s %s", kind, status)


def error_code(exc: BaseException | None) -> str:
    if exc is None:
        return ""
    code = getattr(exc, "code", "")
    return f"{type(exc).__name__}:{code}" if isinstance(code, str) and code.isidentifier() else type(exc).__name__


@contextmanager
def timed(kind: str, name: str = ""):
    """``with timed("assistant", "anthropic") as entry: ...; entry["count"] = tokens`` - ok, or failed with the
    error's class; the error goes on."""
    started, entry = time.monotonic(), {"count": None, "status": OK}
    try:
        yield entry
    except BaseException as exc:
        record(kind, name, FAILED, duration_ms=(time.monotonic() - started) * 1000, code=error_code(exc))
        raise
    record(kind, name, entry["status"], duration_ms=(time.monotonic() - started) * 1000, count=entry["count"])


def since(started: float) -> int:
    return int((time.monotonic() - started) * 1000)
