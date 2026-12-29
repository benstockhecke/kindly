"""
Writing into the person's Google or Outlook calendar (request, 2026-12-09: "Das sollte der Nutzer entscheiden
können"; ADR-0140).

Reading the calendars stays with the secret iCal address (ADR-0090): it cannot write. Writing needs the
person's consent at Google or Microsoft (OAuth, the way of ADR-0097), so it is a connection of its own that
the person switches on by connecting it: "Google Calendar (write)" and "Outlook Calendar (write)".

* kindly writes into a calendar "kindly" of its own in that account, never into the person's other
  calendars. At Google the access allows nothing else (``calendar.app.created``: calendars this app made and
  their events); Microsoft has no such narrow right, so the limit there is kindly's own.
* What goes there is decided in ``planner.mirror``: the entries of kindly's calendar the person made or
  accepted. Changed in kindly, changed there; deleted in kindly, deleted there.
* Nothing is read from these calendars, unless the person switches it on for Outlook (ADR-0170): then its
  appointments are read through Microsoft Graph instead of an iCal address (data type "events", opt-in), and
  the calendar written to can be one of the person's own (settings, ``sources.write_settings``).

The web process only sends the person to the consent page and stores the one-time code; the worker exchanges
it (client secret, worker only) and keeps the refreshed tokens encrypted.
"""

from __future__ import annotations

import base64
import json
import logging
import time
from datetime import date, datetime, timedelta
from urllib.parse import quote, urlencode

import httpx
from django.conf import settings
from django.db import models, transaction
from django.utils.translation import gettext_noop

from core import net
from core.routers import DATABASE

from . import keys
from .adapters import (
    AccountInfo,
    Adapter,
    AuthError,
    Page,
    RateLimited,
    Record,
    SourceError,
    TransientError,
    parse_retry_after,
)

logger = logging.getLogger("kindly.worker")
WRITERS = ("gcal_write", "outlook_write")
TIMEOUT = httpx.Timeout(20.0)
RETRY_DELAYS = (1.0, 3.0)
EARLY = 120  # seconds: a token about to expire is refreshed before use


def writers(subject_id=None):
    from sources.models import SourceConnection

    found = SourceConnection.objects.filter(source__in=WRITERS, status=SourceConnection.Status.ACTIVE)
    return found.filter(subject_id=subject_id) if subject_id is not None else found


def mark(subject_id) -> None:
    """An entry changed: the writing connections are due. One UPDATE, which merges into the options in the
    database, so a push running at the same moment cannot lose it (it holds the row; this waits)."""
    from django.db import DatabaseError

    try:
        with transaction.atomic(using=DATABASE):  # a savepoint: a role without the right must not break the save
            writers(subject_id).update(
                options=models.Func(
                    models.F("options"),
                    models.Value({"due": True}, output_field=models.JSONField()),
                    function="",
                    arg_joiner=" || ",
                    output_field=models.JSONField(),
                )
            )
    except DatabaseError:
        logger.warning("calendar write: could not mark as due")


def summary(conn) -> dict:
    options = conn.options or {}
    written = options.get("events") or {}
    return {
        "count": sum(1 for v in written.values() if not v.get("gone")),
        "written_at": options.get("written_at"),
        "errors": options.get("errors") or 0,
        "due": bool(options.get("due")),
    }


class Gone(Exception):
    """The event or the calendar is no longer there (deleted by the person)."""


def _id_token_subject(id_token) -> str | None:
    """The account's stable id ("sub") from the ID token. The token comes straight from the provider's token
    endpoint over TLS, so its signature need not be checked (OpenID Connect Core 3.1.3.7)."""
    if not isinstance(id_token, str) or id_token.count(".") != 2:
        return None
    part = id_token.split(".")[1]
    try:
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (ValueError, TypeError):
        return None
    sub = claims.get("sub") if isinstance(claims, dict) else None
    return sub if isinstance(sub, str) and sub else None


class CalendarWriter(Adapter):
    """Common part: consent, tokens, HTTP. Subclasses know their provider's addresses and event format."""

    oauth = True
    writes = True  # the pages show what is written instead of data types
    credential_fields: dict[str, str] = {}
    data_types: dict = {}
    version = "1"
    rate_limit = (300, 60.0)
    authorize_endpoint = token_endpoint = api = scope = ""
    client_id_key = client_secret_key = ""  # sources/keys.py (ADR-0175)
    consent_host = ""  # for the CSP's form-action

    def __init__(self, transport: httpx.BaseTransport | None = None, sleep=time.sleep, clock=time.time):
        super().__init__()
        self._client = net.client(
            timeout=TIMEOUT, transport=transport, headers={"Accept": "application/json", "User-Agent": "kindly/1"}
        )
        self._sleep, self._clock = sleep, clock

    # -- consent and tokens --

    def client_id(self) -> str:
        return keys.value(self.client_id_key)

    def configured(self) -> bool:
        return bool(self.client_id())

    def authorize_params(self) -> dict:
        return {}

    def authorize_url(self, redirect_uri: str, state: str) -> str:
        return (
            self.authorize_endpoint
            + "?"
            + urlencode(
                {
                    "response_type": "code",
                    "client_id": self.client_id(),
                    "redirect_uri": redirect_uri,
                    "scope": self.scope,
                    "state": state,
                    **self.authorize_params(),
                }
            )
        )

    def _token_request(self, data: dict) -> dict:
        client_id, secret = self.client_id(), keys.secret(self.client_secret_key)
        if not client_id or not secret:
            raise SourceError(gettext_noop("this source is not set up on this server"))
        self.throttle()
        try:
            response = self._client.post(
                self.token_endpoint, data={**data, "client_id": client_id, "client_secret": secret}
            )
        except httpx.TransportError:
            raise TransientError(gettext_noop("the source could not be reached")) from None
        if response.status_code in (400, 401):
            raise AuthError(
                gettext_noop("the access was withdrawn at the source; please connect again"),
                detail=f"HTTP {response.status_code}",
            )
        if response.status_code != 200:
            raise TransientError(gettext_noop("the source could not be reached"), detail=f"HTTP {response.status_code}")
        try:
            body = response.json()
        except ValueError:
            body = None
        if not isinstance(body, dict) or not isinstance(body.get("access_token"), str):
            raise AuthError(gettext_noop("the source did not confirm the access; please connect again"))
        return body

    def _tokens(self, body: dict, previous: dict | None = None) -> dict:
        refresh = body.get("refresh_token") or (previous or {}).get("refresh_token")
        if not isinstance(refresh, str) or not refresh:
            raise AuthError(gettext_noop("the source did not confirm the access; please connect again"))
        expires = body.get("expires_in") if isinstance(body.get("expires_in"), int) else 3600
        return {
            "access_token": body["access_token"],
            "refresh_token": refresh,
            "expires_at": int(self._clock()) + expires,
        }

    def verify(self, credentials: dict) -> AccountInfo:
        if "refresh_token" in credentials:  # checked again: the access still works
            renewed = self.fresh({**credentials, "expires_at": 0})
            return AccountInfo(external_id=str(credentials.get("account", "")), credentials=renewed)
        code, redirect_uri = credentials.get("code"), credentials.get("redirect_uri")
        if not isinstance(code, str) or not code:
            raise AuthError(gettext_noop("no key stored"))
        body = self._token_request(
            {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri, **self.token_params()}
        )
        account = _id_token_subject(body.get("id_token"))
        if account is None:
            raise AuthError(gettext_noop("the source did not confirm the access; please connect again"))
        return AccountInfo(external_id=account, credentials={**self._tokens(body), "account": account})

    def token_params(self) -> dict:
        return {}

    def fresh(self, credentials: dict) -> dict | None:
        """New credentials when the access token is (about to be) expired, else None."""
        if credentials.get("access_token") and credentials.get("expires_at", 0) > self._clock() + EARLY:
            return None
        body = self._token_request(
            {
                "grant_type": "refresh_token",
                "refresh_token": credentials.get("refresh_token", ""),
                **self.token_params(),
            }
        )
        return {**credentials, **self._tokens(body, credentials)}

    def fetch(self, credentials: dict, request) -> Page:  # nothing is read from here
        return Page(records=[])

    # -- HTTP --

    def call(self, credentials: dict, method: str, path: str, body=None) -> dict:
        """One call to the calendar interface. Gone for 404/410."""
        error: Exception = TransientError(gettext_noop("the source could not be reached"))
        for attempt in range(len(RETRY_DELAYS) + 1):
            self.throttle()
            try:
                response = self._client.request(
                    method,
                    self.api + path,
                    json=body,
                    headers={"Authorization": f"Bearer {credentials['access_token']}"},
                )
            except httpx.TransportError:
                error = TransientError(gettext_noop("the source could not be reached"))
            else:
                status = response.status_code
                if status == 401:
                    raise AuthError(
                        gettext_noop("the access was withdrawn at the source; please connect again"), detail="HTTP 401"
                    )
                if status in (404, 410):
                    raise Gone
                if status == 429:
                    raise RateLimited(retry_after=parse_retry_after(response.headers.get("Retry-After")) or 60)
                if status == 409:
                    return {"conflict": True}
                if status < 300:
                    if status == 204 or not response.content:
                        return {}
                    try:
                        found = response.json()
                    except ValueError:
                        found = None
                    return found if isinstance(found, dict) else {}
                if status < 500 and status != 403:
                    raise SourceError(gettext_noop("the source refused the entry"), detail=f"HTTP {status}")
                error = TransientError(gettext_noop("the source could not be reached"), detail=f"HTTP {status}")
            if attempt < len(RETRY_DELAYS):
                self._sleep(RETRY_DELAYS[attempt])
        raise error

    # -- calendar and events (provider specific) --

    def create_calendar(self, credentials: dict) -> str:
        raise NotImplementedError

    def event_body(self, event: dict) -> dict:
        raise NotImplementedError

    def create_event(self, credentials: dict, calendar: str, event: dict) -> str:
        raise NotImplementedError

    def update_event(self, credentials: dict, calendar: str, event_id: str, event: dict) -> None:
        raise NotImplementedError

    def delete_event(self, credentials: dict, calendar: str, event_id: str) -> None:
        raise NotImplementedError

    def ical_uid(self, credentials: dict, calendar: str, event_id: str) -> str:
        """The event's iCal UID there: how it shows in the calendar read as a link (sources.ical)."""
        return ""


class Made(str):
    """The id of an event kindly wrote, with its iCal UID (``ical``): in a calendar read as a link the event goes
    by that, not by its id (request, 2026-12-17: kindly knows its entries)."""

    ical = ""

    @classmethod
    def of(cls, event_id: str, ical) -> Made:
        made = cls(event_id)
        made.ical = str(ical or "")[:300]
        return made


def _times(event: dict):
    """(start, end) as dates (all day, end exclusive) or local datetimes."""
    day: date = event["day"]
    if event["start"] is None:
        return day, day + timedelta(days=1)
    start = datetime.combine(day, event["start"])
    end = datetime.combine(day, event["end"]) if event["end"] else start + timedelta(minutes=30)
    return start, end


READ_BACK, READ_AHEAD = timedelta(days=31), timedelta(days=92)


def _appointment(event, calendar: dict | None = None) -> Record | None:
    """One Graph event as an appointment like those of an iCal calendar (sources.ical); Graph answers in UTC."""
    from datetime import UTC
    from zoneinfo import ZoneInfo

    if not isinstance(event, dict) or not event.get("id") or event.get("isCancelled"):
        return None
    try:
        begin = datetime.fromisoformat(str(event["start"]["dateTime"])[:19])
        finish = datetime.fromisoformat(str(event["end"]["dateTime"])[:19])
    except (KeyError, TypeError, ValueError):
        return None
    local = ZoneInfo(settings.TIME_ZONE)
    show = str(event.get("showAs") or "busy")
    if event.get("isAllDay"):
        first, last = begin.date(), max(finish.date(), begin.date() + timedelta(days=1))
        starts, ends, tz = first.isoformat(), last.isoformat(), ""
        at = datetime.combine(first, datetime.min.time(), local)
    else:
        begin, finish = begin.replace(tzinfo=UTC).astimezone(local), finish.replace(tzinfo=UTC).astimezone(local)
        starts, ends, tz = begin.isoformat(), max(begin, finish).isoformat(), settings.TIME_ZONE
        at = begin
    payload = {
        "uid": str(event["id"]),
        "start": starts,
        "end": ends,
        "all_day": bool(event.get("isAllDay")),
        "tz": tz,
        "busy": show in ("busy", "oof", "tentative", "workingElsewhere"),
        "tentative": show == "tentative",
        "away": show == "oof",
        "recurring": event.get("type") in ("occurrence", "exception"),
        "title": str(event.get("subject") or "")[:200],
        "location": str((event.get("location") or {}).get("displayName") or "")[:200],
        "calendar": str((calendar or {}).get("name") or "")[:80],
        # how kindly knows what it wrote itself: an occurrence of its weekly entry by the series (planner.external)
        "series": str(event.get("seriesMasterId") or "")[:300],
        "ical_uid": str(event.get("iCalUId") or "")[:300],
    }
    return Record(key=str(event["id"]), payload=payload, occurred_at=at, occurred_tz=tz or settings.TIME_ZONE)


class GoogleWriter(CalendarWriter):
    authorize_endpoint = "https://accounts.google.com/o/oauth2/v2/auth"
    token_endpoint = "https://oauth2.googleapis.com/token"
    api = "https://www.googleapis.com/calendar/v3"
    # only calendars kindly made itself and their events; "openid" for the account's id
    scope = "openid https://www.googleapis.com/auth/calendar.app.created"
    client_id_key, client_secret_key = "google_client_id", "google_client_secret"
    consent_host = "https://accounts.google.com"

    def authorize_params(self) -> dict:
        # offline: a refresh token; consent: Google gives one only on the consent screen
        return {"access_type": "offline", "prompt": "consent", "include_granted_scopes": "false"}

    def create_calendar(self, credentials):
        found = self.call(
            credentials, "POST", "/calendars", {"summary": settings.KINDLY_BRAND_NAME, "timeZone": settings.TIME_ZONE}
        )
        if not isinstance(found.get("id"), str):
            raise SourceError(gettext_noop("the source refused the entry"))
        return found["id"]

    def event_body(self, event):
        start, end = _times(event)
        if isinstance(start, datetime):
            when = (
                {"dateTime": start.isoformat(), "timeZone": settings.TIME_ZONE},
                {"dateTime": end.isoformat(), "timeZone": settings.TIME_ZONE},
            )
        else:
            when = ({"date": start.isoformat()}, {"date": end.isoformat()})
        return {
            "summary": event["title"],
            "description": event["description"],
            "start": when[0],
            "end": when[1],
            "recurrence": ["RRULE:FREQ=WEEKLY"] if event["weekly"] else [],
            "transparency": "transparent" if event["start"] is None or event.get("free") else "opaque",
            "reminders": {"useDefault": False, "overrides": []},
        }

    def _events(self, calendar):
        return f"/calendars/{quote(calendar, safe='')}/events"

    def create_event(self, credentials, calendar, event):
        found = self.call(credentials, "POST", self._events(calendar), self.event_body(event))
        if not isinstance(found.get("id"), str):
            raise SourceError(gettext_noop("the source refused the entry"))
        return Made.of(found["id"], found.get("iCalUID"))

    def update_event(self, credentials, calendar, event_id, event):
        self.call(credentials, "PUT", f"{self._events(calendar)}/{quote(event_id, safe='')}", self.event_body(event))

    def delete_event(self, credentials, calendar, event_id):
        self.call(credentials, "DELETE", f"{self._events(calendar)}/{quote(event_id, safe='')}")

    def ical_uid(self, credentials, calendar, event_id):
        found = self.call(credentials, "GET", f"{self._events(calendar)}/{quote(event_id, safe='')}")
        return str(found.get("iCalUID") or "")[:300]


DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


class MicrosoftWriter(CalendarWriter):
    api = "https://graph.microsoft.com/v1.0"
    scope = "openid offline_access https://graph.microsoft.com/Calendars.ReadWrite"
    client_id_key, client_secret_key = "microsoft_client_id", "microsoft_client_secret"
    consent_host = "https://login.microsoftonline.com"

    def _tenant(self) -> str:
        return keys.value("microsoft_tenant") or "common"

    @property
    def authorize_endpoint(self):
        return f"https://login.microsoftonline.com/{self._tenant()}/oauth2/v2.0/authorize"

    @property
    def token_endpoint(self):
        return f"https://login.microsoftonline.com/{self._tenant()}/oauth2/v2.0/token"

    def authorize_params(self) -> dict:
        return {"response_mode": "query"}

    def token_params(self) -> dict:
        return {"scope": self.scope}

    def create_calendar(self, credentials):
        found = self.call(credentials, "POST", "/me/calendars", {"name": settings.KINDLY_BRAND_NAME})
        if found.get("conflict"):  # made before (and its id lost): the one with that name
            listed = self.call(credentials, "GET", "/me/calendars?$select=id,name&$top=100")
            found = next(
                (
                    c
                    for c in listed.get("value", [])
                    if isinstance(c, dict) and c.get("name") == settings.KINDLY_BRAND_NAME
                ),
                {},
            )
        if not isinstance(found.get("id"), str):
            raise SourceError(gettext_noop("the source refused the entry"))
        return found["id"]

    def calendars(self, credentials, writable: bool = True) -> list[dict]:
        """The person's calendars, by default those kindly may write into (``canEdit``), the main one marked."""
        found, path = [], "/me/calendars?$select=id,name,canEdit,isDefaultCalendar&$top=100"
        while path:
            page = self.call(credentials, "GET", path)
            found += [
                c
                for c in page.get("value", [])
                if isinstance(c, dict) and c.get("id") and (c.get("canEdit") or not writable)
            ]
            following = page.get("@odata.nextLink")
            path = (
                following.removeprefix(self.api)
                if isinstance(following, str) and following.startswith(self.api)
                else ""
            )
        return found

    def fetch(self, credentials: dict, request) -> Page:
        """The appointments of the calendars the person ticked, or else of the main calendar and of the calendar
        set in kindly (ADR-0170, only when switched on), from a month back to three months ahead, in the same form as an iCal calendar
        (sources.ical). What kindly wrote itself is left out where the appointments are used
        (planner.external), so what the person put into kindly's calendar there still counts."""
        from django.utils import timezone

        if request.data_type != "events":
            raise SourceError(gettext_noop("this data type is no longer available"))
        renewed = self.fresh(credentials)
        if renewed is not None:
            credentials = renewed
        now = timezone.now()
        window = (
            f"startDateTime={(now - READ_BACK).strftime('%Y-%m-%dT%H:%M:%SZ')}"
            f"&endDateTime={(now + READ_AHEAD).strftime('%Y-%m-%dT%H:%M:%SZ')}"
            "&$select=id,subject,location,start,end,isAllDay,showAs,type,isCancelled,seriesMasterId,iCalUId&$top=200"
        )
        records = []
        configured = (request.options or {}).get("calendar")
        chosen = set(((request.options or {}).get("write") or {}).get("read_calendars") or [])
        for calendar in self.calendars(credentials, writable=False):
            if chosen:  # the calendars the person ticked (request, 2026-12-13
                if calendar["id"] not in chosen:
                    continue
            elif not (calendar.get("isDefaultCalendar") or calendar["id"] == configured):
                continue
            path = f"/me/calendars/{quote(calendar['id'], safe='')}/calendarView?{window}"
            while path:
                page = self.call(credentials, "GET", path)
                for event in page.get("value", []):
                    found = _appointment(event, calendar)
                    if found is not None:
                        records.append(found)
                following = page.get("@odata.nextLink")
                path = (
                    following.removeprefix(self.api)
                    if isinstance(following, str) and following.startswith(self.api)
                    else ""
                )
        return Page(records=records, credentials=renewed)

    def event_body(self, event):
        start, end = _times(event)
        all_day = not isinstance(start, datetime)
        if all_day:
            start, end = datetime.combine(start, datetime.min.time()), datetime.combine(end, datetime.min.time())
        how = event.get("how") or {}  # the person's settings (ADR-0170)
        body = {
            "subject": event["title"],
            "body": {"contentType": "text", "content": event["description"]},
            "start": {"dateTime": start.isoformat(), "timeZone": settings.TIME_ZONE},
            "end": {"dateTime": end.isoformat(), "timeZone": settings.TIME_ZONE},
            "isAllDay": all_day,
            # an entry the assistant marked free (a routine, a walk) shows as free (request, 2026-12-18
            "showAs": "free" if all_day or event.get("free") else (how.get("show_as") or "busy"),
            "isReminderOn": bool(how.get("reminder")) and not all_day,
            "recurrence": None,
        }
        if body["isReminderOn"]:
            body["reminderMinutesBeforeStart"] = int(how["reminder"])
        if event["weekly"]:
            body["recurrence"] = {
                "pattern": {
                    "type": "weekly",
                    "interval": 1,
                    "daysOfWeek": [DAYS[event["day"].weekday()]],
                    "firstDayOfWeek": "monday",
                },
                "range": {"type": "noEnd", "startDate": event["day"].isoformat()},
            }
        return body

    def create_event(self, credentials, calendar, event):
        found = self.call(
            credentials, "POST", f"/me/calendars/{quote(calendar, safe='')}/events", self.event_body(event)
        )
        if not isinstance(found.get("id"), str):
            raise SourceError(gettext_noop("the source refused the entry"))
        return Made.of(found["id"], found.get("iCalUId"))

    def update_event(self, credentials, calendar, event_id, event):
        self.call(credentials, "PATCH", f"/me/events/{quote(event_id, safe='')}", self.event_body(event))

    def delete_event(self, credentials, calendar, event_id):
        self.call(credentials, "DELETE", f"/me/events/{quote(event_id, safe='')}")

    def ical_uid(self, credentials, calendar, event_id):
        found = self.call(credentials, "GET", f"/me/events/{quote(event_id, safe='')}?$select=iCalUId")
        return str(found.get("iCalUId") or "")[:300]
