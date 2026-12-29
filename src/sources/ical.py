"""
Calendars by their secret iCal address (ADR-0090): Google Calendar and
Outlook.com publish a calendar as an ``.ics`` file under an address only the
person knows. kindly only reads it; nobody has to register an app and no
sign-in of the person is involved.

The address is a secret like a key (stored encrypted, never shown again).
It may only point to the calendar service of the source (``hosts``): a
worker that fetches any address it is given could be turned against the
internal network.

Each run reads the whole file and lists every occurrence from a year ago to
half a year ahead, recurring events expanded (``recurring-ical-events``).
One occurrence is one record. Kept per occurrence: start, end, all day,
busy or free, tentative, title and location (the person wants to see them),
nothing else: no description, no participants, no organiser. Cancelled
occurrences are left out. Older occurrences stay stored when the file no
longer lists them (``DataType.listed_back``).

Titles and locations are text other people can write (an invitation lands in
the calendar without being accepted). They are shown escaped on the pages
and reach the assistant only through ``assistant.foreign.clean``.
"""

from __future__ import annotations

import hashlib
import logging
import re
from datetime import UTC, date, datetime, time, timedelta
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import httpx
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from core import net

from .adapters import (
    AccountInfo,
    Adapter,
    AuthError,
    Capabilities,
    DataType,
    FetchRequest,
    InvalidResponse,
    Page,
    RateLimited,
    Record,
    TransientError,
)

logger = logging.getLogger("kindly.worker")
logging.getLogger("httpx").setLevel(logging.WARNING)  # the address is the secret: never in a log

TIMEOUT = httpx.Timeout(30.0)
MAX_BYTES = 15 * 1024 * 1024
BACK = timedelta(days=365)  # how far back each run lists
AHEAD = timedelta(days=183)  # and how far ahead
LISTED_BACK = timedelta(days=30)  # deleted at the source: noticed for this long
MAX_OCCURRENCES = 20_000
MAX_TEXT = 200
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _text(value) -> str:
    text = CONTROL.sub(" ", str(value or ""))
    return re.sub(r"\s+", " ", text).strip()[:MAX_TEXT]


def _tz_name(moment) -> str:
    """The IANA name of the event's time zone, if the file uses one
    (Outlook writes Windows names such as "W. Europe Standard Time")."""
    tz = getattr(moment, "tzinfo", None)
    key = getattr(tz, "key", "") or ""
    return key if "/" in key else ""


def _aware(moment) -> datetime:
    """A start or end as an aware datetime; floating times are local to kindly."""
    if moment.tzinfo is None:
        return moment.replace(tzinfo=ZoneInfo(settings.TIME_ZONE))
    return moment


def occurrence(event) -> dict | None:
    """What kindly keeps of one occurrence, or None (cancelled, unusable)."""
    if str(event.get("STATUS", "")).upper() == "CANCELLED":
        return None
    uid = _text(event.get("UID"))
    start = event.get("DTSTART")
    if not uid or start is None:
        return None
    try:
        begin, finish = event.start, event.end
    except Exception:  # noqa: BLE001 - an event without a usable start or end is skipped
        return None
    all_day = isinstance(begin, date) and not isinstance(begin, datetime)
    if all_day:
        finish = (
            finish
            if isinstance(finish, date) and not isinstance(finish, datetime) and finish > begin
            else begin + timedelta(days=1)
        )
        starts, ends = begin.isoformat(), finish.isoformat()
        tz = ""
    else:
        if not isinstance(finish, datetime):
            finish = begin
        begin, finish = _aware(begin), _aware(finish)
        if finish < begin:
            finish = begin
        starts, ends, tz = begin.isoformat(), finish.isoformat(), _tz_name(begin)
    busy_status = str(event.get("X-MICROSOFT-CDO-BUSYSTATUS", "")).upper()
    transparent = str(event.get("TRANSP", "")).upper() == "TRANSPARENT"
    busy = busy_status in ("BUSY", "OOF", "TENTATIVE") if busy_status else not transparent
    recurrence = event.get("RECURRENCE-ID")
    return {
        "uid": uid,
        "start": starts,
        "end": ends,
        "all_day": all_day,
        "tz": tz,
        "busy": busy,
        "tentative": str(event.get("STATUS", "")).upper() == "TENTATIVE" or busy_status == "TENTATIVE",
        "away": busy_status == "OOF",
        "recurring": recurrence is not None or event.get("RRULE") is not None,
        "title": _text(event.get("SUMMARY")),
        "location": _text(event.get("LOCATION")),
    }


def key_of(found: dict) -> str:
    """Stable per occurrence: the event and its own start (a moved
    occurrence of a series keeps its key through RECURRENCE-ID)."""
    return hashlib.sha256(f"{found['uid']}|{found['_original']}".encode()).hexdigest()[:40]


def parse(content: bytes, now: datetime) -> list[Record]:
    import icalendar
    import recurring_ical_events

    try:
        calendar = icalendar.Calendar.from_ical(content)
    except Exception:  # noqa: BLE001 - not a calendar
        raise InvalidResponse(gettext_noop("the address does not deliver a calendar")) from None
    if calendar.name != "VCALENDAR":
        raise InvalidResponse(gettext_noop("the address does not deliver a calendar"))
    try:
        events = recurring_ical_events.of(calendar, skip_bad_series=True).between(now - BACK, now + AHEAD)
    except Exception as error:  # noqa: BLE001 - a broken series must not hide the reason
        logger.info("calendar expansion failed: %s", type(error).__name__)
        raise InvalidResponse(gettext_noop("the calendar could not be read")) from None
    records: dict[str, Record] = {}
    for event in events:
        found = occurrence(event)
        if found is None:
            continue
        recurrence = event.get("RECURRENCE-ID")
        original = recurrence.dt if recurrence is not None else event.start
        if isinstance(original, datetime):
            original = _aware(original).astimezone(UTC).isoformat()
        else:
            original = original.isoformat()
        key = key_of({**found, "_original": original})
        at = None if found["all_day"] else datetime.fromisoformat(found["start"]).astimezone(UTC)
        if found["all_day"]:
            at = datetime.combine(date.fromisoformat(found["start"]), time(), ZoneInfo(settings.TIME_ZONE)).astimezone(
                UTC
            )
        records[key] = Record(key=key, payload=found, occurred_at=at, occurred_tz=found["tz"])
        if len(records) > MAX_OCCURRENCES:
            raise InvalidResponse(gettext_noop("the calendar has too many entries"))
    return list(records.values())


class ICalAdapter(Adapter):
    """Base of the calendar sources; a source names its label and hosts."""

    version = "1"
    hosts: tuple[str, ...] = ()
    credential_fields = {"url": _("Secret address in iCal format")}
    data_types = {
        "events": DataType(
            "events",
            _("Appointments"),
            Capabilities(full_list=True),
            domains=("stress",),
            description=_(
                "Your appointments with time, title and location (no description, no participants), "
                "for hints on stress and time management."
            ),
            listed_back=LISTED_BACK,
        ),
    }
    rate_limit = (60, 60.0)

    def __init__(self, transport: httpx.BaseTransport | None = None, now=timezone.now):
        super().__init__()
        self._client = net.client(
            timeout=TIMEOUT,
            transport=transport,
            follow_redirects=False,
            headers={"User-Agent": "kindly/1", "Accept": "text/calendar"},
        )
        self._now = now

    def allowed(self, url: str) -> bool:
        try:
            parts = urlsplit(url)
        except ValueError:
            return False
        return (
            parts.scheme == "https"
            and parts.hostname in self.hosts
            and parts.port in (None, 443)
            and not parts.username
            and not parts.password
        )

    def _download(self, credentials: dict) -> bytes:
        url = str(credentials.get("url", "")).strip()
        if url.startswith("webcal://"):
            url = "https://" + url[len("webcal://") :]
        if not url:
            raise AuthError(gettext_noop("no address stored"))
        if not self.allowed(url):
            raise AuthError(gettext_noop("this is not an address of this calendar service"))
        for _hop in range(3):  # a redirect may only lead to the same service
            self.throttle()
            try:
                with self._client.stream("GET", url) as response:
                    if response.is_redirect:
                        target = str(response.next_request.url) if response.next_request else ""
                        if not self.allowed(target):
                            raise InvalidResponse(gettext_noop("the address redirects elsewhere"))
                        url = target
                        continue
                    if response.status_code in (401, 403, 404, 410):
                        raise AuthError(
                            gettext_noop("the calendar address is no longer valid"),
                            detail=f"HTTP {response.status_code}",
                        )
                    if response.status_code == 429:
                        raise RateLimited(retry_after=600)
                    if response.status_code >= 500:
                        raise TransientError(
                            gettext_noop("the source reported a temporary problem"),
                            detail=f"HTTP {response.status_code}",
                        )
                    if response.status_code != 200:
                        raise InvalidResponse(
                            gettext_noop("the source answered with an unexpected status"),
                            detail=f"HTTP {response.status_code}",
                        )
                    body = bytearray()
                    for chunk in response.iter_bytes():
                        body.extend(chunk)
                        if len(body) > MAX_BYTES:
                            raise InvalidResponse(gettext_noop("the calendar is too large"))
                    return bytes(body)
            except httpx.TransportError:
                raise TransientError(gettext_noop("the source could not be reached")) from None
        raise InvalidResponse(gettext_noop("the address redirects too often"))

    def verify(self, credentials: dict) -> AccountInfo:
        parse(self._download(credentials), self._now())
        url = str(credentials.get("url", "")).strip().replace("webcal://", "https://", 1)
        # The secret address itself is the account; a new address is a new calendar.
        return AccountInfo(external_id="ical-" + hashlib.sha256(url.encode()).hexdigest()[:24])

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        if request.data_type != "events":
            raise InvalidResponse(gettext_noop("this data type is no longer available"))
        return Page(records=parse(self._download(credentials), self._now()))
