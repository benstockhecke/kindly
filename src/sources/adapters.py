"""
The interface every data source implements (ADR-0005).

An adapter knows *how* to talk to one source: check a credential, fetch one
page of records. It describes per data type what the source can do
(``Capabilities``). The shared sync logic (``sources.sync``) decides *what* to
fetch and when, stores the records and keeps the progress. A new source is a
new adapter, registered in ``sources.registry``; nothing else changes.

Adapters raise the errors defined here. Their messages are shown to the user
and stored in ``import_run``, so they must never contain credentials or data.
"""

from __future__ import annotations

import threading
import time
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from django.utils.translation import gettext_noop


class Strategy(StrEnum):
    """How a data type is synchronised; chosen by the sync logic."""

    CHANGE_FEED = "change_feed"  # events since a position, including deletions
    MODIFIED_SINCE = "modified_since"  # records changed since a point in time
    TIME_WINDOW = "time_window"  # records in a time range, range length limited
    FULL_LIST = "full_list"  # the complete list; reveals deletions by absence


@dataclass(frozen=True)
class Capabilities:
    change_feed: bool = False
    modified_since: bool = False
    # Longest time range the source accepts in one request.
    time_window: timedelta | None = None
    full_list: bool = False
    # Data can (also) be imported from a file the user uploads.
    manual_import: bool = False


@dataclass(frozen=True)
class DataType:
    name: str
    label: str
    capabilities: Capabilities
    # Incremental fetches reach this far back behind the last complete point,
    # so late or corrected data at the source is picked up (overlap).
    overlap: timedelta = timedelta(hours=1)
    # Areas of life this data belongs to (health.domains): what a person can
    # share with a trainer, doctor ... (ADR-0014). Empty: never shared.
    domains: tuple[str, ...] = ()
    # Source modules (ADR-0030): what the data type holds, in plain words for
    # the person choosing what kindly fetches ...
    description: str = ""
    # ... and the other data types of the same source it needs, if any.
    requires: tuple[str, ...] = ()
    # Full lists that only reach this far back (a calendar feed lists the
    # recent past and the future): stored records that happened before are
    # never counted missing, so history is kept. None: the list is complete.
    listed_back: timedelta | None = None
    # Fetched only after the person switched it on (``options["opted_in"]``, ADR-0170): e.g. reading a calendar
    # through a connection that was made for writing, whose consent said kindly reads nothing there.
    opt_in: bool = False


@dataclass(frozen=True)
class AccountInfo:
    external_id: str
    # OAuth sources (ADR-0097): the credential to keep from now on, e.g. the
    # access token the worker got for a one-time code. None: keep what is stored.
    credentials: dict | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Record:
    key: str  # the source's own, stable id of the record
    payload: dict = field(default_factory=dict)  # unchanged source data
    updated_at: datetime | None = None
    occurred_at: datetime | None = None  # UTC
    occurred_tz: str = ""  # IANA time zone, if the source says
    deleted: bool = False  # explicit deletion event


@dataclass(frozen=True)
class FetchRequest:
    data_type: str
    strategy: Strategy
    # Continuation from the previous page (or, for change feeds, the stored
    # feed position); None for the first page.
    cursor: Any = None
    since: datetime | None = None  # change feed (first run) and modified-since
    start: datetime | None = None  # time window
    end: datetime | None = None  # time window
    # The connection's settings (``SourceConnection.options``), for a source that reads what the person chose
    # there (ADR-0170: Outlook reads its main calendar and the one set in kindly). Never credentials.
    options: dict | None = None
    # The person the fetch is for: to encrypt what must not stand in plain text in the raw data (a task's title,
    # ADR-0177). Never sent anywhere.
    subject_id: Any = None


@dataclass(frozen=True)
class Page:
    records: list[Record]
    # Where to continue. For change feeds the cursor after the last page is
    # the position for the next run and is stored; it must be JSON-serialisable.
    cursor: Any = None
    has_more: bool = False
    # Account id, if the response reveals it; checked against the connection.
    account_id: str | None = None
    # Changed credentials the worker stores (e.g. "registered" at Polar, IMP-09); None: unchanged.
    credentials: dict | None = None


# --- Errors -------------------------------------------------------------------


class SourceError(Exception):
    """Base class. ``str(error)`` is shown to the user: no secrets, no data.

    Use fixed English messages marked with ``gettext_noop``; the pages
    translate them when displaying. ``detail`` is a short technical note
    for the curious and for support ("HTTP 404"), shown as it is: never
    the source's answer text, which may contain data.
    """

    kind = "invalid"  # what the person can do about it: see sources/problems.py

    def __init__(self, message: str = "", detail: str = ""):
        super().__init__(message)
        self.detail = detail[:100]


class AuthError(SourceError):
    """The credential was rejected. The user has to reconnect."""

    kind = "auth"


MIN_RETRY_AFTER, MAX_RETRY_AFTER = 60.0, 6 * 3600.0


def parse_retry_after(value, default: float = 60.0) -> float:
    """Seconds to wait from a Retry-After value: seconds or an HTTP date (RFC 9110, 10.2.3), always finite
    and between a minute and six hours. "1e12", "nan" or a date stopped the worker's pass before (test of
    2026-12-07, IMP-01, IMP-05)."""
    import math
    from email.utils import parsedate_to_datetime

    seconds = None
    if isinstance(value, (int, float)):
        seconds = float(value)
    elif isinstance(value, str) and value.strip():
        try:
            seconds = float(value.strip())
        except ValueError:
            try:
                from datetime import UTC, datetime

                moment = parsedate_to_datetime(value.strip())
                if moment.tzinfo is None:
                    moment = moment.replace(tzinfo=UTC)
                seconds = (moment - datetime.now(UTC)).total_seconds()
            except (TypeError, ValueError, IndexError, OverflowError):
                seconds = None
    if seconds is None or not math.isfinite(seconds):
        seconds = default
    return min(max(seconds, MIN_RETRY_AFTER), MAX_RETRY_AFTER)


class RateLimited(SourceError):
    kind = "rate"

    def __init__(self, message: str = gettext_noop("rate limited by the source"), retry_after: float = 60):
        super().__init__(message)
        self.retry_after = parse_retry_after(retry_after)


class TransientError(SourceError):
    """Temporary problem (timeout, 5xx); try again later."""

    kind = "temporary"


class InvalidResponse(SourceError):
    """The source answered with something unusable; nothing is stored."""


# --- Rate limiting --------------------------------------------------------------


class RateLimiter:
    """
    At most ``max_requests`` per ``period`` seconds (sliding window).

    One instance per adapter and process, shared by all users: Hevy, for
    example, limits per IP address, not per account. Adapters call
    ``acquire()`` before every request.
    """

    def __init__(self, max_requests: int, period: float, clock=time.monotonic, sleep=time.sleep):
        self.max_requests, self.period = max_requests, period
        self._clock, self._sleep = clock, sleep
        self._sent: deque[float] = deque()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        with self._lock:
            while True:
                now = self._clock()
                while self._sent and self._sent[0] <= now - self.period:
                    self._sent.popleft()
                if len(self._sent) < self.max_requests:
                    self._sent.append(now)
                    return
                self._sleep(self._sent[0] + self.period - now)


# --- Adapter --------------------------------------------------------------------


class Adapter(ABC):
    source: str  # stable identifier, stored in the database
    label: str  # name shown to users
    version: str  # recorded in import_run; raise when behaviour changes
    # Fields the user enters on the connect page: name -> label.
    credential_fields: dict[str, str] = {"api_key": "API key"}
    data_types: dict[str, DataType] = {}
    # (requests, seconds) or None.
    rate_limit: tuple[int, float] | None = None
    # Shown on the data sources page; False for kindly's own entries.
    listed = True
    # A short guide on the connect page (request, 2026-12-12: "mit Bildern"): (text, picture or "") per step, the
    # picture a real screenshot of the source's page under static/sources/guides/, cut to what matters.
    connect_steps: tuple = ()
    # One line on the overview of the modules (ADR-0031): what it brings.
    summary = ""
    # OAuth (ADR-0097): the person agrees on the source's own page instead of
    # entering a key; the source sends them back with a one-time code, which
    # the worker exchanges for a token in ``verify``.
    oauth = False

    def configured(self) -> bool:
        """Whether this server can offer the source: a service that needs kindly's own app there (Polar, Google,
        Microsoft, YAZIO) only with its client id, from the administration or the environment (ADR-0175)."""
        return True

    def authorize_url(self, redirect_uri: str, state: str) -> str:
        """OAuth sources: the source's consent page."""
        raise NotImplementedError

    def __init__(self) -> None:
        self.limiter = RateLimiter(*self.rate_limit) if self.rate_limit else None

    def throttle(self) -> None:
        if self.limiter:
            self.limiter.acquire()

    @abstractmethod
    def verify(self, credentials: dict) -> AccountInfo:
        """Check the credential and return the account it belongs to."""

    @abstractmethod
    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        """Fetch one page."""


# --- File sources (ADR-0011) ------------------------------------------------------


@dataclass
class FileImport:
    """What a file source makes of one uploaded archive."""

    account_id: str  # e.g. the device serial number; must be a registered device
    device_label: str = ""  # e.g. the product name, shown in the device list
    # Paths (as in the archive, after the source's own prefix handling) of the
    # original files to keep encrypted as RawFile.
    files: dict[str, str] = field(default_factory=dict)  # stored path -> archive path
    records: dict[str, list[Record]] = field(default_factory=dict)  # data type -> records
    ignored: int = 0  # members that are not part of the source's format


class FileSource(Adapter):
    """
    A source whose data arrives as an uploaded archive (e.g. a ZIP of a
    device's memory card) instead of being fetched. Parsing runs in the worker,
    never in the web process: the files are untrusted input.
    """

    credential_fields: dict[str, str] = {}
    # Shown on the upload page: how to get the archive.
    upload_help = ""
    # Steps in plain words, shown first (UXP-05); upload_help then folds away as details.
    upload_steps: tuple = ()
    max_upload_bytes = 4 * 1024**3
    # ADR-0160: the upload page may offer to choose a folder (a memory card) instead of a ZIP; the page packs it.
    folder_upload = False
    # (what the box says, a pattern of paths the page then leaves out, in JavaScript's syntax, case ignored)
    skippable: tuple | None = None
    size_hint = ""  # how large a first upload may be and how to keep later ones small
    # "+ Enter" (ADR-0166): its tile shows only with one of these modules on (empty: for everyone), with this icon
    needs: tuple[str, ...] = ()
    icon = "folder-heart"

    def verify(self, credentials: dict) -> AccountInfo:
        raise SourceError(gettext_noop("this source is imported from files"))

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        raise SourceError(gettext_noop("this source is imported from files"))

    def data_type_of_file(self, path: str) -> str | None:
        """The data type an original file belongs to, so it is not kept when
        the person switched that data type off (ADR-0030). None: always kept."""
        return None

    @abstractmethod
    def import_archive(self, archive, device_tz: str) -> FileImport:
        """Read the archive (``sources.files.Archive``) and describe what to keep.
        An empty ``account_id`` means the files do not name the device: the
        connection's known device is assumed (refused on the first upload)."""

    def single_file(self, head: bytes) -> str | None:
        """For an upload that is not a ZIP: the path it has in the source's
        layout, judged by its first bytes; None if it is not a known file."""
        return None
