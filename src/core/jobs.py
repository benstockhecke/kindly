"""
The worker's jobs (ADR-0099): one table, kinds registered by the apps.

Each app registers its kinds of work in ``AppConfig.ready()``:

* ``find()`` names the items that are due, from the app's own tables, as
  (ref, subject id). The app's tables stay the truth (an upload "uploaded",
  a sync "due"); the job table only says who does what next.
* ``handle(ref, subject_id)`` does one item and returns whether it did work
  (False: nothing to do any more, e.g. another worker had it). Either way the
  job goes. ``raise Later()`` keeps it for another try in a minute (a
  connection still being checked after a temporary error).

The worker (``run_worker``) plans what is due (``plan``), then always takes
the next due job with the highest priority (``claim``: ``SELECT ... FOR
UPDATE SKIP LOCKED``), so several workers can run side by side without doing
the same job twice. Short work a person waits for (a package photo, a new
connection) comes before long fetches.

An error in a handler is retried with growing pauses; after ``MAX_ATTEMPTS``
the job stays "failed" for a day (the item is not tried again before), then
it goes and the item may be planned again. A job whose worker died is free
again after ``LEASE``.
"""

from __future__ import annotations

import logging
import signal
import threading
import time
from collections.abc import Callable, Iterable
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .contributions import Contributions
from .routers import DATABASE

logger = logging.getLogger("kindly.worker")

MAX_ATTEMPTS = 5
LEASE = timedelta(hours=2)  # longer than the longest job (a large upload, a long backfill block)
KEEP_FAILED = timedelta(days=1)
AGAIN = timedelta(seconds=60)  # a handler said "later"

# Priorities: higher first.
INTERACTIVE = 100  # a person waits on the page (photo, lookup, new connection, action at a source)
SOON = 60  # a person asked for it, but does not wait on the page (laboratory report, upload, analysis)
DAILY = 30  # the daily analyses
BACKGROUND = 10  # regular fetching from the sources


class Later(Exception):
    """Raised by a handler: not now, try again in a minute."""


class TimeLimit(Exception):
    """A job ran longer than its kind allows (test of 2026-12-07, AP 5): counted as an error."""


@dataclass(frozen=True)
class Kind:
    key: str
    priority: int
    find: Callable[[], Iterable[tuple]]
    handle: Callable[[str, object], bool]
    # Longest run of one job; a file of a few hundred bytes could otherwise keep the worker busy for hours
    # (U-1). Only enforced in the worker's main thread (signal.alarm).
    seconds: int = 30 * 60


KINDS: dict[str, Kind] = {}

# Threads beside the jobs, for work that must answer within seconds (the
# Pwned Passwords check while someone chooses a password): functions
# (stop event) -> None, registered by their app.
services = Contributions("threads of the worker")


def register(kind: Kind) -> None:
    KINDS[kind.key] = kind


def plan(now=None) -> int:
    """Turn what the apps find due into jobs; an item already planned is not planned twice."""
    from .models import Job

    now = now or timezone.now()
    _recover(now)
    added = 0
    for kind in KINDS.values():
        try:
            found = list(kind.find())
        except Exception as exc:  # noqa: BLE001 - one kind must not stop the others
            logger.warning("finding %s failed: %s", kind.key, type(exc).__name__)
            continue
        if not found:
            continue
        jobs = [
            Job(kind=kind.key, ref=str(ref), subject_id=subject_id, priority=kind.priority, due_at=now)
            for ref, subject_id in found
        ]
        added += len(Job.objects.bulk_create(jobs, ignore_conflicts=True))
    return added


def _recover(now) -> None:
    from .models import Job

    stuck = Job.objects.filter(status=Job.RUNNING, started_at__lt=now - LEASE)
    # a job whose worker died (memory, a crash) comes back, but not for ever (AP 5)
    stuck.filter(attempts__gte=MAX_ATTEMPTS).update(status=Job.FAILED, last_error="worker died")
    stuck.update(status=Job.QUEUED, due_at=now)
    Job.objects.filter(status=Job.FAILED, started_at__lt=now - KEEP_FAILED).delete()


def claim(now=None):
    """The next due job with the highest priority, marked as running; None if there is none."""
    from .models import Job

    now = now or timezone.now()
    with transaction.atomic(using=DATABASE):
        job = (
            Job.objects.select_for_update(skip_locked=True)
            .filter(status=Job.QUEUED, due_at__lte=now, kind__in=list(KINDS))
            .order_by("-priority", "due_at", "id")
            .first()
        )
        if job is None:
            return None
        job.status, job.started_at, job.attempts = Job.RUNNING, now, job.attempts + 1
        job.save(update_fields=["status", "started_at", "attempts"])
    return job


@contextmanager
def _limited(seconds: int):
    """Stops a job after ``seconds`` with TimeLimit, in the main thread (elsewhere signals are not allowed)."""
    if seconds <= 0 or threading.current_thread() is not threading.main_thread():
        yield
        return

    def stop(_signum, _frame):
        raise TimeLimit()

    before = signal.signal(signal.SIGALRM, stop)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, before)


def run(job) -> bool:
    """Do one claimed job. Returns whether work was done."""
    from . import oplog  # ADR-0148: each job's kind, outcome and time, nothing of its item
    from .models import Job

    kind = KINDS.get(job.kind)
    started = time.monotonic()
    try:
        with _limited(kind.seconds if kind else 0):
            done = bool(kind.handle(job.ref, job.subject_id)) if kind else False
    except Later:
        Job.objects.filter(pk=job.pk).update(status=Job.QUEUED, due_at=timezone.now() + AGAIN)
        oplog.record("job", job.kind, oplog.LATER, duration_ms=oplog.since(started))
        return False
    except Exception as exc:  # noqa: BLE001 - one job must not stop the worker
        oplog.record("job", job.kind, oplog.FAILED, duration_ms=oplog.since(started), code=oplog.error_code(exc))
        logger.warning("job %s failed: %s", job.kind, type(exc).__name__)
        failed = job.attempts >= MAX_ATTEMPTS
        Job.objects.filter(pk=job.pk).update(
            status=Job.FAILED if failed else Job.QUEUED,
            last_error=type(exc).__name__[:100],
            due_at=timezone.now() + timedelta(minutes=2**job.attempts),
        )
        return False
    Job.objects.filter(pk=job.pk).delete()
    oplog.record("job", job.kind, oplog.OK, duration_ms=oplog.since(started))
    return done


def work(limit: int = 50) -> int:
    """One pass: plan, then do due jobs by priority (planning again in between,
    so that new short work moves ahead). Returns the number done."""
    done = 0
    for _ in range(limit):
        plan()
        job = claim()
        if job is None:
            break
        done += run(job)
    return done
