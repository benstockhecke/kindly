"""This app's sections of the personal data export (ADR-0098, accounts.data)."""

from __future__ import annotations

from core.contributions import export


def _readable(value, subject_id, ref):
    """Encrypted parts of a record (diary notes, titles of planned activities) as the person wrote them,
    not as cipher text (test of 2026-12-07, DB-03). kindly encrypts them bound to the record's key."""
    from core import notes

    if notes.is_box(value):
        return notes.for_export(value, subject_id=subject_id, ref=ref)
    if isinstance(value, dict):
        return {k: _readable(v, subject_id, ref) for k, v in value.items()}
    if isinstance(value, list):
        return [_readable(v, subject_id, ref) for v in value]
    return value


def raw_records(user):
    """Row by row, 500 at a time from the database (the largest section, ADR-0113)."""
    from .models import RawRecord

    for row in (
        RawRecord.objects.order_by("source", "data_type", "occurred_at", "source_key")
        .values(
            "source",
            "external_account_id",
            "data_type",
            "source_key",
            "payload",
            "source_updated_at",
            "occurred_at",
            "occurred_tz",
            "first_seen_at",
            "last_seen_at",
            "deleted_at",
        )
        .iterator(chunk_size=500)
    ):
        row["payload"] = _readable(row["payload"], user.subject_id, row["source_key"])
        yield row


def register() -> None:
    from .models import FileUpload, ImportRun, RawFile, SourceConnection, SourceDevice, SyncState

    export.add(
        "connections",
        lambda user: list(
            SourceConnection.objects.values(
                "source", "external_account_id", "status", "status_detail", "initial_depth_days", "created_at"
            )
        ),
        order=40,
    )
    export.add(
        "devices",
        lambda user: list(
            SourceDevice.objects.order_by("created_at").values(
                "connection__source", "external_id", "label", "created_at", "last_upload_at"
            )
        ),
        order=50,
    )
    export.add(
        "sync_state",
        lambda user: list(
            SyncState.objects.values(
                "connection__source",
                "data_type",
                "strategy",
                "complete_until",
                "backfill_until",
                "last_success_at",
                "last_error",
            )
        ),
        order=60,
    )
    export.add(
        "import_runs",
        lambda user: list(
            ImportRun.objects.order_by("started_at").values(
                "source",
                "data_type",
                "kind",
                "status",
                "adapter_version",
                "started_at",
                "finished_at",
                "created",
                "updated",
                "unchanged",
                "deleted",
                "error",
            )
        ),
        order=70,
    )
    export.add("raw_records", raw_records, order=170)
    # Original files (ADR-0011): listed with their checksum. Their content is
    # encrypted for the worker; the web process cannot read it, so it is not
    # part of this export (open point in docs/stand.md).
    export.add(
        "raw_files",
        lambda user: list(
            RawFile.objects.order_by("source", "path").values(
                "source", "external_account_id", "path", "size", "sha256", "first_seen_at", "last_seen_at"
            )
        ),
        order=180,
    )
    export.add(
        "uploads",
        lambda user: list(
            FileUpload.objects.order_by("created_at").values(
                "connection__source",
                "status",
                "device_tz",
                "size",
                "created_at",
                "finished_at",
                "files_new",
                "files_changed",
                "files_unchanged",
                "files_ignored",
                "error",
            )
        ),
        order=330,
    )
