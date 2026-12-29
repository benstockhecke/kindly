"""
Shared sync logic (ADR-0005). Runs in the worker as ``kindly_worker``.

The adapter says what a source can do; this module decides what to fetch,
stores records idempotently and records progress only after the data it
covers has been stored. Every job runs in the subject context (pseudonym) of the
connection's owner (Row-Level Security, ADR-0006, ADR-0008). The worker never
learns which account a subject belongs to.

Two kinds of jobs:

* ``verify_connection``: a newly connected credential is checked once; the
  account id at the source is recorded and the sync states are created.
* ``run_sync``: one run for one data type of one connection.

Error messages that end up in the database or the log never contain
credentials or source data: adapter errors carry safe messages by contract,
anything else is recorded by its type name only.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import zoneinfo
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_noop

from core import contributions
from core.rls import session_subject
from core.routers import DATABASE

from . import crypto, housekeeping, registry
from .adapters import (
    Adapter,
    AuthError,
    Capabilities,
    DataType,
    FetchRequest,
    InvalidResponse,
    Page,
    RateLimited,
    Record,
    SourceError,
    Strategy,
    TransientError,
    parse_retry_after,
)
from .models import ImportRun, RawRecord, SourceConnection, SourceCredential, SyncState

logger = logging.getLogger("kindly.sync")

# A claimed job is not picked up again for this long (crash protection).
LEASE = timedelta(minutes=30)
# Time-window backfill: blocks per run, and the pause before the next run.
BACKFILL_BLOCKS_PER_RUN = 10
BACKFILL_PAUSE = timedelta(minutes=1)
# Retry after errors: 5 min, 10 min, 20 min ... at most 6 hours.
BACKOFF_BASE = timedelta(minutes=5)
BACKOFF_MAX = timedelta(hours=6)
# A record missing from this many full listings in a row counts as deleted.
MISSING_LISTINGS_BEFORE_DELETE = 2
# Safety net for runaway pagination.
MAX_PAGES_PER_FETCH = 10_000


def moved_on(cursor, seen: set):
    """The next page's position must be new: a source that sends the same page again would otherwise be
    asked 10,000 times (test of 2026-12-07, IMP-06)."""
    key = json.dumps(cursor, sort_keys=True, default=str)
    if cursor is None or key in seen:
        raise InvalidResponse(gettext_noop("the source repeated a page"))
    seen.add(key)
    return cursor


class AccountMismatch(SourceError):
    kind = "account"


def sync_interval(source: str | None = None) -> timedelta:
    """How often a source is fetched: as set in the administration for this
    source, else for all sources (ADR-0027); before anything is set there,
    KINDLY_SYNC_INTERVAL_MINUTES."""
    from .models import Schedule

    row = Schedule.objects.filter(pk=1).values_list("sync_minutes", "source_minutes").first()
    if row is None:
        return timedelta(minutes=settings.KINDLY_SYNC_INTERVAL_MINUTES)
    minutes, per_source = row
    return timedelta(minutes=(per_source or {}).get(source) or minutes)


def choose_strategy(capabilities: Capabilities) -> Strategy | None:
    """Best available strategy; None if the data type can only be imported manually."""
    if capabilities.change_feed:
        return Strategy.CHANGE_FEED
    if capabilities.modified_since:
        return Strategy.MODIFIED_SINCE
    if capabilities.time_window:
        return Strategy.TIME_WINDOW
    if capabilities.full_list:
        return Strategy.FULL_LIST
    return None


def safe_message(exc: Exception) -> str:
    if isinstance(exc, SourceError):
        return str(exc)[:300]
    return f"internal error ({type(exc).__name__})"


def backoff(failures: int) -> timedelta:
    # Exponent capped: 2**7 * 5 min is already beyond the maximum, and large
    # exponents would overflow timedelta.
    return min(BACKOFF_BASE * 2 ** min(max(failures - 1, 0), 7), BACKOFF_MAX)


def load_credentials(conn: SourceConnection) -> dict:
    from . import places

    cred = SourceCredential.objects.get(connection=conn)
    found = crypto.decrypt(cred.ciphertext, kid=cred.key_id, subject_id=conn.subject_id, connection_id=conn.pk)
    return places.overlay(conn, found)  # a place changed on its own counts (request, 2026-12-21


def _moves(conn: SourceConnection) -> bool:
    """A weather source names a place or a station, not a person's account (crypto.NOT_ACCOUNTS): a changed place,
    or the next station when the nearest may not be read, is no other account."""
    return conn.source in crypto.NOT_ACCOUNTS


def store_credentials(conn: SourceConnection, credentials: dict) -> None:
    """Replace the stored credential (the worker may: refreshed or exchanged OAuth tokens)."""
    key_id, ciphertext = crypto.encrypt(credentials, subject_id=conn.subject_id, connection_id=conn.pk)
    SourceCredential.objects.filter(connection=conn).update(key_id=key_id, ciphertext=ciphertext)


def set_status(conn: SourceConnection, status: str, detail: str = "") -> None:
    conn.status, conn.status_detail = status, detail[:300]
    conn.save(update_fields=["status", "status_detail", "updated_at"])


# --- Verification ---------------------------------------------------------------


def verify_pending() -> int:
    """Verify all newly connected credentials. Returns the number handled."""
    pending = list(
        SourceConnection.objects.filter(status=SourceConnection.Status.PENDING).values_list("pk", "subject_id")
    )
    for connection_id, subject_id in pending:
        verify_connection(connection_id, subject_id)
    return len(pending)


def verify_connection(connection_id: int, subject_id) -> None:
    with session_subject(subject_id), transaction.atomic(using=DATABASE):
        conn = (
            SourceConnection.objects.select_for_update(skip_locked=True)
            .filter(pk=connection_id, status=SourceConnection.Status.PENDING)
            .first()
        )
        if conn is None:
            return  # handled meanwhile, or another worker has it
        from .pause import is_paused

        if is_paused(conn.source):
            return  # paused by the administration (ADR-0151): stays "being verified" until resumed
        now = timezone.now()
        adapter = _adapter_or_none(conn)
        run = ImportRun.objects.create(
            subject_id=subject_id,
            connection=conn,
            source=conn.source,
            kind=ImportRun.Kind.VERIFY,
            adapter_version=adapter.version if adapter else "",
            started_at=now,
        )
        try:
            if adapter is None:
                raise SourceError(gettext_noop("this source is no longer available"))
            info = adapter.verify(load_credentials(conn))
            account = crypto.account_hmac(conn.source, info.external_id)  # never the id itself (DA-24, ADR-0116)
            if conn.external_account_id and account != conn.external_account_id and not _moves(conn):
                raise AccountMismatch(gettext_noop("the credential belongs to a different account"))
            conn.external_account_id = account
            if info.credentials is not None:  # e.g. the token for a one-time OAuth code (ADR-0097)
                store_credentials(conn, info.credentials)
            conn.status, conn.status_detail = SourceConnection.Status.ACTIVE, ""
            conn.save(update_fields=["external_account_id", "status", "status_detail", "updated_at"])
            _ensure_sync_states(conn, adapter, now)
            run.status = ImportRun.Status.SUCCESS
        except (RateLimited, TransientError) as exc:  # stays pending, tried again soon
            run.status, run.error = ImportRun.Status.FAILED, safe_message(exc)
        except SourceError as exc:
            run.status, run.error = ImportRun.Status.FAILED, safe_message(exc)
            set_status(conn, SourceConnection.Status.NEEDS_ATTENTION, safe_message(exc))
            # the page shows why (sources/problems.py reads the states with this error): "Erneut prüfen" kept no
            # detail before (request, 2026-12-14, fddb)
            SyncState.objects.filter(connection=conn).update(
                last_error=safe_message(exc),
                last_error_kind=exc.kind,
                last_error_detail=exc.detail,
                last_attempt_at=now,
            )
        except Exception as exc:  # bug or unexpected answer: stop, let the user retry
            run.status, run.error = ImportRun.Status.FAILED, safe_message(exc)
            set_status(conn, SourceConnection.Status.NEEDS_ATTENTION, safe_message(exc))
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "error", "finished_at"])
        from core import oplog

        oplog.record(
            "verify",
            conn.source,
            oplog.OK if run.status == ImportRun.Status.SUCCESS else oplog.FAILED,
            duration_ms=(run.finished_at - now).total_seconds() * 1000,
            code="" if run.status == ImportRun.Status.SUCCESS else "error",
        )
        logger.info("verify connection=%s source=%s status=%s", conn.pk, conn.source, run.status)


def _adapter_or_none(conn: SourceConnection) -> Adapter | None:
    try:
        return registry.get(conn.source)
    except registry.UnknownSource:
        return None


def opted_out(conn: SourceConnection, data_type) -> bool:
    """A data type fetched only on request (ADR-0170) that the person has not switched on."""
    return bool(getattr(data_type, "opt_in", False)) and data_type.name not in (
        (conn.options or {}).get("opted_in") or []
    )


def _ensure_sync_states(conn: SourceConnection, adapter: Adapter, now: datetime) -> None:
    for data_type in adapter.data_types.values():
        if opted_out(conn, data_type):
            continue
        strategy = choose_strategy(data_type.capabilities)
        if strategy is None:
            continue
        target = now - timedelta(days=conn.initial_depth_days) if strategy == Strategy.TIME_WINDOW else None
        state, created = SyncState.objects.get_or_create(
            connection=conn,
            data_type=data_type.name,
            defaults={
                "subject_id": conn.subject_id,
                "strategy": strategy,
                "next_run_at": now,
                "backfill_target": target,
            },
        )
        if not created:
            state.next_run_at = now
            state.save(update_fields=["next_run_at"])


# --- Sync runs ------------------------------------------------------------------


ABANDONED = timedelta(hours=3)  # longer than any run (a large upload: 90 minutes)


def close_abandoned(conn, now) -> None:
    """Runs of this connection left "running" by a worker that died: closed as failed (test of 2026-12-07,
    IMP-08). In the person's context, like every query of the runs."""
    ImportRun.objects.filter(connection=conn, status=ImportRun.Status.RUNNING, started_at__lt=now - ABANDONED).update(
        status=ImportRun.Status.FAILED, finished_at=now, error=gettext_noop("the run was interrupted")
    )


def due_jobs(limit: int = 50) -> list[tuple[int, int]]:
    """(sync_state id, subject id) of due jobs, across all subjects."""
    return list(
        SyncState.objects.filter(next_run_at__lte=timezone.now())
        .order_by("next_run_at")
        .values_list("pk", "subject_id")[:limit]
    )


def run_due(limit: int = 50) -> int:
    done = 0
    for state_id, subject_id in due_jobs(limit):
        done += run_sync(state_id, subject_id)
    return done


def run_sync(state_id: int, subject_id) -> bool:
    """One run for one data type. Returns False if the job was not claimed."""
    with session_subject(subject_id):
        now = timezone.now()
        claimed = SyncState.objects.filter(pk=state_id, next_run_at__lte=now).update(next_run_at=now + LEASE)
        if not claimed:
            return False
        state = SyncState.objects.select_related("connection").get(pk=state_id)
        conn = state.connection
        close_abandoned(conn, now)
        adapter = _adapter_or_none(conn)
        data_type = adapter.data_types.get(state.data_type) if adapter else None

        from .pause import RECHECK, is_paused

        if is_paused(conn.source):
            # Paused by the administration for everybody (ADR-0151): nothing is asked; look again soon.
            state.next_run_at = now + min(RECHECK, sync_interval(conn.source))
            state.save(update_fields=["next_run_at"])
            return True
        if data_type is not None and (data_type.name in (conn.switched_off or []) or opted_out(conn, data_type)):
            # Switched off by the person (ADR-0030): nothing is fetched; look again
            # later, so switching it on continues where it stopped.
            state.next_run_at = now + sync_interval(conn.source)
            state.save(update_fields=["next_run_at"])
            return True
        if conn.status != SourceConnection.Status.ACTIVE or data_type is None:
            # Not runnable (needs attention, being verified, source removed):
            # look again later instead of busy-looping.
            state.next_run_at = now + sync_interval(conn.source)
            if data_type is None:
                state.last_error = gettext_noop("this data type is no longer available")
            state.save(update_fields=["next_run_at", "last_error"])
            return True

        run = ImportRun.objects.create(
            subject_id=subject_id,
            connection=conn,
            source=conn.source,
            data_type=state.data_type,
            kind=ImportRun.Kind.SYNC,
            strategy=state.strategy,
            adapter_version=adapter.version,
            started_at=now,
        )
        job = Job(adapter=adapter, data_type=data_type, conn=conn, state=state, run=run, now=now)
        try:
            job.credentials = load_credentials(conn)
            job.check_account()
            more = STRATEGIES[Strategy(state.strategy)](job)
        except Exception as exc:
            job.fail(exc)
            housekeeping.count("runs_failed")
        else:
            job.succeed(more)
            housekeeping.count("runs_ok")
            _translate(job.run, conn)
        housekeeping.forget_old_runs(conn)
        logger.info(
            "sync connection=%s source=%s type=%s status=%s created=%d updated=%d unchanged=%d deleted=%d",
            conn.pk,
            conn.source,
            state.data_type,
            run.status,
            run.created,
            run.updated,
            run.unchanged,
            run.deleted,
        )
        return True


def _translate(run: ImportRun, conn: SourceConnection, account: str | None = None) -> None:
    """Common model (ADR-0015): translate what the run brought."""
    run.mapped, run.mapping_warnings = contributions.translate_import(conn, account)
    run.save(update_fields=["mapped", "mapping_warnings"])


@dataclass
class Job:
    adapter: Adapter
    data_type: DataType
    conn: SourceConnection
    state: SyncState
    run: ImportRun
    now: datetime
    credentials: dict = field(default_factory=dict, repr=False)
    # File sources: the device the records belong to (default: the connection's account).
    account: str | None = None

    @property
    def account_id(self) -> str:
        return self.conn.external_account_id if self.account is None else self.account

    # -- talking to the adapter --

    def check_account(self) -> None:
        info = self.adapter.verify(self.credentials)
        self._check_account_id(info.external_id)

    def _check_account_id(self, account_id: str | None) -> None:
        if account_id is None:
            return
        account = crypto.account_hmac(self.conn.source, account_id)
        if account == self.conn.external_account_id:
            return
        if _moves(self.conn):  # another place or station: no one else's account (request, 2026-12-21
            self.conn.external_account_id = account
            self.conn.save(update_fields=["external_account_id", "updated_at"])
            return
        raise AccountMismatch(gettext_noop("the credential now belongs to a different account"))

    def fetch(self, **kwargs) -> Page:
        page = self.adapter.fetch(
            self.credentials,
            FetchRequest(
                data_type=self.data_type.name,
                strategy=Strategy(self.state.strategy),
                options=dict(self.conn.options or {}),
                subject_id=self.conn.subject_id,
                **kwargs,
            ),
        )
        self._check_account_id(page.account_id)
        validate(page)
        if isinstance(page.credentials, dict) and page.credentials != self.credentials:
            store_credentials(self.conn, page.credentials)
            self.credentials = page.credentials
        return page

    def pages(self, **kwargs):
        """All pages of one request, following the adapter's continuation cursor."""
        cursor = kwargs.pop("cursor", None)
        seen: set = set()
        if cursor is not None:
            moved_on(cursor, seen)
        for _ in range(MAX_PAGES_PER_FETCH):
            page = self.fetch(cursor=cursor, **kwargs)
            yield page
            if not page.has_more:
                return
            cursor = moved_on(page.cursor, seen)
        raise InvalidResponse(gettext_noop("the source returned too many pages"))

    # -- storing --

    def store(self, records: list[Record]) -> set[str]:
        """Upsert one page of records. Returns the keys of the present records."""
        latest = {r.key: r for r in records}  # within a page, the last one wins
        existing = {
            r.source_key: r
            for r in RawRecord.objects.filter(
                subject_id=self.conn.subject_id,
                source=self.conn.source,
                external_account_id=self.account_id,
                data_type=self.data_type.name,
                source_key__in=list(latest),
            )
        }
        new, changed, seen_again = [], [], []
        for key, record in latest.items():
            row = existing.get(key)
            if record.deleted:
                if row is not None and row.deleted_at is None:
                    row.deleted_at, row.last_seen_at = self.now, self.now
                    changed.append(row)
                    self.run.deleted += 1
                continue
            digest = payload_hash(record.payload)
            if row is None:
                new.append(
                    RawRecord(
                        subject_id=self.conn.subject_id,
                        source=self.conn.source,
                        external_account_id=self.account_id,
                        data_type=self.data_type.name,
                        source_key=key,
                        payload=record.payload,
                        payload_sha256=digest,
                        source_updated_at=record.updated_at,
                        occurred_at=record.occurred_at,
                        occurred_tz=record.occurred_tz,
                        first_seen_at=self.now,
                        last_seen_at=self.now,
                        device=device_of(record.payload),
                    )
                )
            elif row.payload_sha256 != digest or row.deleted_at is not None:
                row.payload, row.payload_sha256 = record.payload, digest
                row.source_updated_at, row.occurred_at = record.updated_at, record.occurred_at
                row.occurred_tz, row.deleted_at = record.occurred_tz, None
                row.device = device_of(record.payload)
                row.last_seen_at, row.missing_in_full_syncs = self.now, 0
                changed.append(row)
                self.run.updated += 1
            else:
                seen_again.append(row.pk)
        RawRecord.objects.bulk_create(new)
        RawRecord.objects.bulk_update(
            changed,
            [
                "payload",
                "payload_sha256",
                "source_updated_at",
                "occurred_at",
                "occurred_tz",
                "deleted_at",
                "last_seen_at",
                "missing_in_full_syncs",
                "device",
            ],
        )
        RawRecord.objects.filter(pk__in=seen_again).update(last_seen_at=self.now, missing_in_full_syncs=0)
        self.run.created += len(new)
        self.run.unchanged += len(seen_again)
        return {key for key, record in latest.items() if not record.deleted}

    def save_state(self, **fields) -> None:
        for name, value in fields.items():
            setattr(self.state, name, value)
        self.state.save(update_fields=list(fields))

    def store_page(self, page: Page, **state_fields) -> set[str]:
        """Records and progress in one transaction: progress never runs ahead."""
        with transaction.atomic(using=DATABASE):
            keys = self.store(page.records)
            if state_fields:
                self.save_state(**state_fields)
        return keys

    # -- outcome --

    def succeed(self, more_to_do: bool) -> None:
        self.save_state(
            failures=0,
            last_attempt_at=self.now,
            last_success_at=self.now,
            last_error="",
            last_error_kind="",
            last_error_detail="",
            next_run_at=self.now + (BACKFILL_PAUSE if more_to_do else sync_interval(self.conn.source)),
        )
        self._finish(ImportRun.Status.SUCCESS)

    def fail(self, exc: Exception) -> None:
        from core.oplog import error_code

        self.error_kind = error_code(exc)
        message = safe_message(exc)
        if isinstance(exc, RateLimited):
            failures, wait = self.state.failures, timedelta(seconds=parse_retry_after(exc.retry_after))
        else:
            failures = self.state.failures + 1
            wait = backoff(failures)
        if isinstance(exc, (AuthError, AccountMismatch)):
            set_status(self.conn, SourceConnection.Status.NEEDS_ATTENTION, message)
            wait = sync_interval(self.conn.source)
        if not isinstance(exc, SourceError):
            logger.warning("sync connection=%s failed: %s", self.conn.pk, type(exc).__name__)
        self.save_state(
            failures=failures,
            last_attempt_at=self.now,
            last_error=message,
            last_error_kind=getattr(exc, "kind", "internal") if isinstance(exc, SourceError) else "internal",
            last_error_detail=getattr(exc, "detail", ""),
            next_run_at=self.now + wait,
        )
        self.run.error = message
        self._finish(ImportRun.Status.FAILED)

    def _finish(self, status: str) -> None:
        self.run.status, self.run.finished_at = status, timezone.now()
        from core import oplog  # ADR-0148: quality by source and data type, no person

        run = self.run
        oplog.record(
            "sync",
            f"{self.conn.source}/{self.state.data_type}",
            oplog.OK if status == ImportRun.Status.SUCCESS else oplog.FAILED,
            duration_ms=(run.finished_at - run.started_at).total_seconds() * 1000 if run.started_at else None,
            count=(run.created or 0) + (run.updated or 0),
            code=getattr(self, "error_kind", ""),
        )
        self.run.save(update_fields=["status", "finished_at", "error", "created", "updated", "unchanged", "deleted"])

    @property
    def initial_since(self) -> datetime:
        return self.now - timedelta(days=self.conn.initial_depth_days)


# --- Validation -----------------------------------------------------------------


def device_of(payload) -> str:
    """The measuring device a record names (Garmin: ``deviceId``), kept as a column so that finding device
    changes reads no payload (DA-29, ZUG-10)."""
    found = payload.get("deviceId") if isinstance(payload, dict) else None
    return str(found)[:64] if found not in (None, "") else ""


def payload_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


MAX_RECORD_BYTES = 1024 * 1024  # one record as JSON (IMP-03)


def without_nul(value):
    """PostgreSQL's jsonb takes no NUL character: one in a note blocked the data type for good (IMP-02)."""
    if isinstance(value, str):
        return value.replace("\x00", "")
    if isinstance(value, dict):
        return {without_nul(k): without_nul(v) for k, v in value.items()}
    if isinstance(value, list):
        return [without_nul(v) for v in value]
    return value


def validate(page: Page) -> None:
    """Reject the whole page if any record is unusable: nothing is stored. NUL characters are removed."""
    if not isinstance(page.records, list):
        raise InvalidResponse(gettext_noop("invalid page"))
    for index, record in enumerate(page.records):
        if not isinstance(record, Record) or not isinstance(record.key, str) or not 0 < len(record.key) <= 200:
            raise InvalidResponse(gettext_noop("record without a valid key"))
        if not record.deleted and not isinstance(record.payload, dict):
            raise InvalidResponse(gettext_noop("record payload is not an object"))
        record = page.records[index] = dataclasses.replace(
            record, key=record.key.replace("\x00", ""), payload=without_nul(record.payload)
        )
        try:
            size = len(json.dumps(record.payload))
        except (TypeError, ValueError):
            raise InvalidResponse(gettext_noop("record payload is not JSON")) from None
        if size > MAX_RECORD_BYTES:
            raise InvalidResponse(gettext_noop("a record is too large"))
        for moment in (record.occurred_at, record.updated_at):
            if moment is not None and timezone.is_naive(moment):
                raise InvalidResponse(gettext_noop("timestamp without time zone"))
        if record.occurred_tz:
            try:
                zoneinfo.ZoneInfo(record.occurred_tz)
            except (zoneinfo.ZoneInfoNotFoundError, ValueError):
                raise InvalidResponse(gettext_noop("unknown time zone")) from None


# --- Strategies -----------------------------------------------------------------
# Each returns True if more work remains (backfill), so the next run comes soon.


def sync_change_feed(job: Job) -> bool:
    """Follow the source's change feed from the stored position. The position
    after each page is stored together with the page's records."""
    cursor = job.state.cursor
    since = job.initial_since if cursor is None else None
    seen: set = set()
    if cursor is not None:
        moved_on(cursor, seen)
    for _ in range(MAX_PAGES_PER_FETCH):
        page = job.fetch(cursor=cursor, since=since)
        job.store_page(page, cursor=page.cursor)
        since = None
        if not page.has_more:
            break
        cursor = moved_on(page.cursor, seen)
    else:
        raise InvalidResponse(gettext_noop("the source returned too many pages"))
    job.save_state(complete_until=job.now)
    return False


def sync_modified_since(job: Job) -> bool:
    """Everything changed since the last complete run, minus the overlap."""
    if job.state.complete_until:
        since = job.state.complete_until - job.data_type.overlap
    else:
        since = job.initial_since
    for page in job.pages(since=since):
        job.store_page(page)
    # The run's start time: changes made during the run are fetched next time.
    job.save_state(complete_until=job.now)
    return False


def _windows(start: datetime, end: datetime, length: timedelta):
    while start < end:
        yield start, min(start + length, end)
        start += length


def sync_time_window(job: Job) -> bool:
    """
    Recent data first (from the last complete point minus the overlap up to
    now), then the initial import backwards in blocks until the target depth.
    Progress is stored after every block.
    """
    state, length, now = job.state, job.data_type.capabilities.time_window, job.now
    target = state.backfill_target or job.initial_since

    if state.complete_until is None:
        start = max(now - length, target)
        job.save_state(backfill_until=start)
    else:
        start = state.complete_until - job.data_type.overlap
    for window_start, window_end in _windows(start, now, length):
        for page in job.pages(start=window_start, end=window_end):
            job.store_page(page)
        job.save_state(complete_until=window_end)

    for _ in range(BACKFILL_BLOCKS_PER_RUN):
        if state.backfill_until <= target:
            break
        window_start = max(target, state.backfill_until - length)
        for page in job.pages(start=window_start, end=state.backfill_until):
            job.store_page(page)
        job.save_state(backfill_until=window_start)
    return state.backfill_until > target


def sync_full_list(job: Job) -> bool:
    """
    The complete list. Afterwards every stored record that was not in it
    counts one missing listing; after two listings in a row it is marked
    deleted (soft delete). A single missing listing proves nothing.
    """
    seen: set[str] = set()
    for page in job.pages():
        seen |= job.store_page(page)

    with transaction.atomic(using=DATABASE):
        stored = RawRecord.objects.filter(
            subject_id=job.conn.subject_id,
            source=job.conn.source,
            external_account_id=job.conn.external_account_id,
            data_type=job.data_type.name,
            deleted_at__isnull=True,
        )
        if job.data_type.listed_back is not None:  # older records are no longer listed, not gone
            stored = stored.filter(
                Q(occurred_at__isnull=True) | Q(occurred_at__gte=job.now - job.data_type.listed_back)
            )
        rows = list(stored.values_list("pk", "source_key", "missing_in_full_syncs"))
        missing = [(pk, count) for pk, key, count in rows if key not in seen]
        # An empty listing although data exists is far more likely a glitch at
        # the source than the user deleting everything: do not count it.
        if seen or not rows:
            gone = [pk for pk, count in missing if count + 1 >= MISSING_LISTINGS_BEFORE_DELETE]
            still = [pk for pk, count in missing if count + 1 < MISSING_LISTINGS_BEFORE_DELETE]
            RawRecord.objects.filter(pk__in=still).update(missing_in_full_syncs=F("missing_in_full_syncs") + 1)
            RawRecord.objects.filter(pk__in=gone).update(
                missing_in_full_syncs=F("missing_in_full_syncs") + 1, deleted_at=job.now
            )
            job.run.deleted += len(gone)
        job.save_state(complete_until=job.now)
    return False


STRATEGIES = {
    Strategy.CHANGE_FEED: sync_change_feed,
    Strategy.MODIFIED_SINCE: sync_modified_since,
    Strategy.TIME_WINDOW: sync_time_window,
    Strategy.FULL_LIST: sync_full_list,
}
