"""
Worker-side housekeeping and status (ADR-0013).

* ``forget_old_runs``: import runs and finished uploads older than
  KINDLY_IMPORT_LOG_DAYS are deleted, per connection, in that subject's
  context (Row-Level Security), right after the worker has worked for it.
* ``heartbeat`` / ``count``: when the worker last ran and how many runs per
  day succeeded or failed, for the administration's status tile. No subject,
  no health data.
"""

from datetime import timedelta

from django.conf import settings
from django.db import DatabaseError
from django.db.models import F
from django.utils import timezone

from .models import FileUpload, ImportRun, WorkerDay, WorkerStatus

# Sources whose "account" is a device's serial number the person sees and types (not hashed).
FILE_SOURCES = {"resmed"}


def forget_old_runs(conn) -> None:
    empty_deleted_payloads(conn.subject_id)  # in the same pass, in the person's context
    cutoff = timezone.now() - timedelta(days=settings.KINDLY_IMPORT_LOG_DAYS)
    ImportRun.objects.filter(connection=conn, started_at__lt=cutoff).delete()
    FileUpload.objects.filter(
        connection=conn,
        created_at__lt=cutoff,
        status__in=[FileUpload.Status.DONE, FileUpload.Status.FAILED],
    ).delete()


def heartbeat(uploads_waiting: int) -> None:
    try:
        WorkerStatus.objects.update_or_create(
            pk=1,
            defaults={"seen_at": timezone.now(), "uploads_waiting": uploads_waiting},
        )
    except DatabaseError:
        pass


def count(field: str) -> None:
    day = timezone.localdate()
    try:
        WorkerDay.objects.get_or_create(day=day)
        WorkerDay.objects.filter(day=day).update(**{field: F(field) + 1})
    except DatabaseError:
        pass


def hash_old_accounts(subject_id) -> bool:
    """core.seal: account ids at the sources stored before 2026-12-08 in plain
    text become keyed hashes (DA-24), on the connection and on every raw record
    of it. File sources (the device's serial number, which the person sees and
    types) keep theirs (ADR-0116)."""
    from .crypto import NOT_ACCOUNTS, account_hmac, is_account_hmac
    from .models import RawRecord, SourceConnection

    done = False
    for conn in SourceConnection.objects.filter(subject_id=subject_id).exclude(external_account_id=""):
        old = conn.external_account_id
        if is_account_hmac(old) or conn.source in FILE_SOURCES or conn.source in NOT_ACCOUNTS:
            continue
        new = account_hmac(conn.source, old)
        RawRecord.objects.filter(subject_id=subject_id, source=conn.source, external_account_id=old).update(
            external_account_id=new
        )
        SourceConnection.objects.filter(pk=conn.pk).update(external_account_id=new)
        done = True
    return done


def empty_deleted_payloads(subject_id, now=None) -> int:
    """Raw records deleted at the source keep their row as a tombstone (so they
    are not imported again), but their content goes after ``TOMBSTONE_DAYS``
    (DA-25): the person expects what they deleted there to go here, too."""
    from .models import RawRecord

    now = now or timezone.now()
    return (
        RawRecord.objects.filter(subject_id=subject_id, deleted_at__lt=now - timedelta(days=TOMBSTONE_DAYS))
        .exclude(payload={})
        .update(payload={})
    )


TOMBSTONE_DAYS = 30
