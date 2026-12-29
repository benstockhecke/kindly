"""This app's kinds of work for the worker (ADR-0099)."""

from __future__ import annotations

from django.utils.translation import gettext_noop

from core.jobs import BACKGROUND, INTERACTIVE, SOON, Kind, Later, register
from core.rls import session_subject


def _verify(ref, subject_id) -> bool:
    """A new key or sign-in: checked once; still "being verified" after a
    temporary error means: again in a minute."""
    from . import sync
    from .models import SourceConnection

    sync.verify_connection(int(ref), subject_id)
    with session_subject(subject_id):
        if SourceConnection.objects.filter(pk=int(ref), status=SourceConnection.Status.PENDING).exists():
            raise Later
    return True


def _pending_connections():
    from .models import SourceConnection

    return SourceConnection.objects.filter(status=SourceConnection.Status.PENDING).values_list("pk", "subject_id")


def _uploads():
    from . import files, housekeeping

    housekeeping.heartbeat(len(files.pending_uploads(limit=1000)))
    for upload_id, subject_id in files.stale_uploads():
        with session_subject(subject_id):
            files.discard_upload(upload_id, gettext_noop("the upload was not completed"))
    return files.pending_uploads(limit=50)


def register_kinds() -> None:
    from . import actions, files, sync

    register(Kind("sources.verify", INTERACTIVE, _pending_connections, _verify))
    register(
        Kind(
            "sources.action",
            INTERACTIVE,
            lambda: actions.pending(limit=20),
            lambda ref, subject_id: actions.run_action(int(ref), subject_id),
        )
    )
    # an archive of several GB takes a while; still never longer than the lease (core.jobs.LEASE)
    register(
        Kind(
            "sources.upload",
            SOON,
            _uploads,
            lambda ref, subject_id: files.process_upload(int(ref), subject_id),
            seconds=90 * 60,
        )
    )
    register(
        Kind(
            "sources.sync",
            BACKGROUND,
            lambda: sync.due_jobs(limit=200),
            lambda ref, subject_id: sync.run_sync(int(ref), subject_id),
        )
    )
