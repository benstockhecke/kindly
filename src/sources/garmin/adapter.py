"""
Garmin adapter, official Connect Personal API with the user's personal API
key. Findings: docs/quellen/garmin.md (sections 9 and 10: structure check
against the live interface on 2026-12-01).

Authentication: the API key is exchanged for a bearer token (JWT, valid
24 hours). The token is kept only in the worker's memory, keyed by a hash of
the API key, and renewed an hour before it expires or when it is rejected.

Garmin has no change feed and no "modified since"; everything is fetched by
time window. Windows are calendar days in the application's time zone
(Europe/Berlin); the sync logic re-fetches the last days on every run
(``overlap``), so late data (sleep, HRV) and days that were still in progress
are picked up.

* Range endpoints (one request per window, window length limited by Garmin):
  daily_summaries, sleep, stress, body_battery, hydration, vo2max.
* Day endpoints (one request per day): heart_rate, hrv, spo2. Only these
  deliver the values across the day (heart rate every 2 minutes, HRV
  readings, SpO2), and Garmin keeps those only for a few months.
* activities: search by date with offset paging, newest first.

One record per day and data type (key: the calendar day), activities per
activity id. Records are stored unchanged. Days without any values (before
the account's history starts, or not yet measured) are skipped.

Account id: ``userProfilePk`` (also ``userProfilePK``, ``ownerId``); the JWT
does not carry it. ``verify`` reads it from the daily summary.

Time: Garmin sends GMT and local times without offset and no IANA zone
(except in activity details, which we do not fetch yet). ``occurred_at`` is
the GMT start where the response has one; ``occurred_tz`` stays empty.

Rate limit: none published; we stay at one request per second.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import threading
import time
from datetime import UTC, date, datetime, timedelta

import httpx
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from core import net

from ..adapters import (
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
    parse_retry_after,
)

BASE_URL = "https://personal.connectapi.garmin.com"
TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
TIMEOUT = httpx.Timeout(30.0)
# Temporary errors within one request: retry after 1 s and 3 s.
RETRY_DELAYS = (1.0, 3.0)
# A cached bearer token is renewed this long before it expires.
TOKEN_RENEW_BEFORE = timedelta(hours=1)
ACTIVITY_PAGE_SIZE = 100  # 1000 was answered with HTTP 500
DAY_OVERLAP = timedelta(days=3)

logging.getLogger("httpx").setLevel(logging.WARNING)

# data type -> (path, how the dates are passed, where the records are)
#   dates: "query" = ?startDate=&endDate=, "path" = /{start}/{end}
#   records: None = the answer is the list, otherwise the field holding it
RANGES = {
    "daily_summaries": ("/usersummary-service/v2/dailysummaries", "query", "data"),
    "sleep": ("/sleep-service/sleep/dailySleepSummariesByDate", "query", None),
    "stress": ("/usersummary-service/stats/stress/daily/{start}/{end}", "path", None),
    "body_battery": ("/wellness-service/wellness/bodyBattery/reports/daily", "query", None),
    "hydration": ("/usersummary-service/stats/hydration/daily/{start}/{end}", "path", None),
    "vo2max": ("/metrics-service/metrics/maxmet/daily/{start}/{end}", "path", None),
}
# data type -> (path, how the day is passed: "query" = ?date=, "path" = /{day})
DAYS = {
    "heart_rate": ("/wellness-service/wellness/dailyHeartRate", "query"),
    "hrv": ("/hrv-service/hrv/{day}", "path"),
    "spo2": ("/wellness-service/wellness/daily/spo2acclimation/{day}", "path"),
}
ACTIVITIES = "/activitylist-service/activities/search/activities"

# Fields that say which day or account a record belongs to, not what was
# measured. A day with nothing but these has no data.
NOT_DATA = {
    "calendarDate",
    "date",
    "userProfilePk",
    "userProfilePK",
    "userProfileId",
    "userId",
    "ownerId",
    "id",
    "uuid",
    "deviceId",
}
ACCOUNT_FIELDS = ("userProfilePk", "userProfilePK", "userProfileId", "ownerId")


def _by_day(
    name: str, label, max_days: int, domains: tuple[str, ...], description, overlap: timedelta = DAY_OVERLAP
) -> DataType:
    """``max_days``: longest range Garmin accepts (measured). A window
    [start, end) touches up to one more calendar day than its length."""
    return DataType(
        name,
        label,
        Capabilities(time_window=timedelta(days=max_days - 1)),
        overlap=overlap,
        domains=domains,
        description=description,
    )


def _gmt(value) -> datetime | None:
    """Garmin GMT times: ISO text without zone, or milliseconds since 1970."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value / 1000, tz=UTC)
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, str) and value:
        try:
            parsed = datetime.fromisoformat(value.replace(" ", "T"))
        except ValueError:
            return None
        return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)
    return None


def has_data(value) -> bool:
    """True if the record holds at least one measured value."""
    if isinstance(value, dict):
        return any(has_data(v) for k, v in value.items() if not (k in NOT_DATA or "imestamp" in k))
    if isinstance(value, list):
        return any(has_data(v) for v in value)
    return value not in (None, "")


def _account_id(*items) -> str | None:
    for item in items:
        if isinstance(item, dict):
            for field in ACCOUNT_FIELDS:
                value = item.get(field)
                if isinstance(value, (int, str)) and not isinstance(value, bool) and str(value):
                    return str(value)
    return None


def _token_expiry(token: str) -> datetime:
    try:
        part = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        return datetime.fromtimestamp(float(claims["exp"]), tz=UTC)
    except (IndexError, KeyError, TypeError, ValueError, OverflowError):
        raise InvalidResponse(gettext_noop("the source returned an unusable access token")) from None


class GarminAdapter(Adapter):
    source = "garmin"
    label = "Garmin"
    summary = _("Watch: sleep, heart, activity and trainings")
    version = "1"
    credential_fields = {
        "api_key": _("Garmin Personal API key (Garmin Connect → Settings → Personal API Token)"),
    }
    # the guide on the connect page (ADR-0171); facts: docs/quellen/garmin.md, section 1 A
    connect_steps = (
        (
            _("Open Garmin Connect in the browser, signed in, at the page for the Personal API Token:"),
            "",
            "https://connect.garmin.com/app/settings/personalApiToken",
        ),
        (
            _("Accept Garmin's additional terms and choose how long the key is valid. One year saves work."),
            "",
            "",
        ),
        (
            _("Copy the key. Garmin shows it only this once."),
            "",
            "",
        ),
        (
            _(
                "Paste it below. About a week before it expires Garmin sends you an e-mail; then create a new one "
                "and enter it here under “Change key”."
            ),
            "",
            "",
        ),
    )
    data_types = {
        t.name: t
        for t in (
            _by_day(
                "daily_summaries",
                _("Daily summaries"),
                90,
                ("activity",),
                _(
                    "Steps, resting heart rate, calories, active minutes, floors, stress and Body Battery of the day, "
                    "breathing rate and blood oxygen as daily values."
                ),
            ),
            _by_day(
                "sleep",
                _("Sleep"),
                31,
                ("sleep",),
                _(
                    "Each night: duration, sleep phases, sleep score, heart rate, breathing and blood oxygen during "
                    "sleep."
                ),
            ),
            _by_day("stress", _("Stress"), 28, ("stress",), _("The stress level across the day as a curve.")),
            _by_day(
                "body_battery", _("Body Battery"), 31, ("stress",), _("The Body Battery across the day as a curve.")
            ),
            _by_day(
                "hydration",
                _("Hydration"),
                31,
                ("nutrition",),
                _("How much you drank, as you entered it in Garmin Connect."),
            ),
            _by_day("vo2max", _("VO2 max"), 90, ("vitals",), _("Garmin's estimate of your maximal oxygen uptake.")),
            _by_day(
                "heart_rate",
                _("Heart rate (across the day)"),
                7,
                ("vitals",),
                _("The heart rate across the day as a curve."),
            ),
            _by_day(
                "hrv",
                _("Heart rate variability (HRV)"),
                7,
                ("vitals",),
                _("Heart rate variability of each night: night average and weekly average."),
            ),
            _by_day("spo2", _("Blood oxygen (SpO2)"), 7, ("vitals",), _("Blood oxygen during the night as a curve.")),
            _by_day(
                "activities",
                _("Activities"),
                90,
                ("training",),
                _(
                    "Your trainings: kind, duration, distance, heart rate, heart rate zones, training effect and load. "
                    "Without titles, notes and GPS positions."
                ),
                overlap=timedelta(days=7),
            ),
        )
    }
    rate_limit = (60, 60.0)

    def __init__(self, transport: httpx.BaseTransport | None = None, sleep=time.sleep, now=timezone.now):
        super().__init__()
        self._client = net.client(
            base_url=BASE_URL,
            timeout=TIMEOUT,
            transport=transport,
            headers={"User-Agent": "kindly/1"},
        )
        self._sleep, self._now = sleep, now
        # sha256(api key) -> (bearer token, expiry). Memory only, never stored.
        self._tokens: dict[str, tuple[str, datetime]] = {}
        self._tokens_lock = threading.Lock()

    # -- HTTP --

    def _send(self, method: str, path: str, headers: dict, params: dict | None = None) -> httpx.Response:
        """One request with retries for temporary problems; maps errors."""
        error: Exception | None = None
        for attempt in range(len(RETRY_DELAYS) + 1):
            self.throttle()
            try:
                response = self._client.request(method, path, params=params, headers=headers)
            except httpx.TransportError:
                error = TransientError(gettext_noop("the source could not be reached"))
            else:
                if response.status_code == 429:
                    raise RateLimited(retry_after=self._retry_after(response))
                if response.status_code >= 500:
                    error = TransientError(
                        gettext_noop("the source reported a temporary problem"), detail=f"HTTP {response.status_code}"
                    )
                else:
                    return response
            if attempt < len(RETRY_DELAYS):
                self._sleep(RETRY_DELAYS[attempt])
        raise error

    @staticmethod
    def _retry_after(response: httpx.Response) -> float:
        try:
            seconds = response.json().get("retryInSeconds")
        except (ValueError, AttributeError):
            seconds = None
        if seconds is None:
            seconds = response.headers.get("retry-after")
        return parse_retry_after(seconds)

    def _token(self, key: str, renew: bool = False) -> str:
        fingerprint = hashlib.sha256(key.encode()).hexdigest()
        with self._tokens_lock:
            cached = self._tokens.get(fingerprint)
            if cached and not renew and cached[1] - self._now() > TOKEN_RENEW_BEFORE:
                return cached[0]
            self._tokens.pop(fingerprint, None)
        response = self._send("POST", TOKEN_PATH, {"Accept": "*/*", "Authorization": f"ApiKey {key}"})
        if response.status_code in (400, 401, 403):
            raise AuthError(gettext_noop("the key was rejected by the source"), detail=f"HTTP {response.status_code}")
        if response.status_code == 404:  # Garmin: "Personal API Key ... does not exist" (deleted or replaced)
            raise AuthError(gettext_noop("the source no longer knows this key"), detail="HTTP 404")
        if response.status_code != 200:
            raise InvalidResponse(
                gettext_noop("the source answered with an unexpected status"), detail=f"HTTP {response.status_code}"
            )
        token = response.text.strip()
        expiry = _token_expiry(token)
        with self._tokens_lock:
            self._tokens[fingerprint] = (token, expiry)
        return token

    def _get(self, credentials: dict, path: str, params: dict | None = None):
        """GET a path; returns the decoded JSON, or None for an empty answer."""
        key = credentials.get("api_key", "")
        if not key:
            raise AuthError(gettext_noop("no key stored"))
        for renew in (False, True):
            token = self._token(key, renew=renew)
            response = self._send(
                "GET", path, {"Accept": "application/json", "Authorization": f"Bearer {token}"}, params
            )
            if response.status_code in (401, 403) and not renew:
                continue  # token revoked or expired early: get a fresh one once
            break
        if response.status_code in (401, 403):
            raise AuthError(gettext_noop("the key was rejected by the source"), detail=f"HTTP {response.status_code}")
        if response.status_code == 204 or (response.status_code == 200 and not response.content):
            return None
        if response.status_code != 200:
            raise InvalidResponse(
                gettext_noop("the source answered with an unexpected status"), detail=f"HTTP {response.status_code}"
            )
        try:
            return response.json()
        except ValueError:
            raise InvalidResponse(gettext_noop("the source did not answer with JSON")) from None

    # -- Adapter interface --

    def verify(self, credentials: dict) -> AccountInfo:
        yesterday = (timezone.localtime(self._now()) - timedelta(days=1)).date().isoformat()
        data = self._get(credentials, RANGES["daily_summaries"][0], {"startDate": yesterday, "endDate": yesterday})
        items = data.get("data") if isinstance(data, dict) else None
        account = _account_id(*(items if isinstance(items, list) else []))
        if account is None:
            # No summary for yesterday (no sync yet): the heart rate answer names the
            # account even for a day without values.
            account = _account_id(self._get(credentials, DAYS["heart_rate"][0], {"date": yesterday}))
        if account is None:
            raise InvalidResponse(gettext_noop("the source did not reveal the account"))
        return AccountInfo(external_id=account)

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        if request.start is None or request.end is None:
            raise InvalidResponse(gettext_noop("this data type is no longer available"))
        first = timezone.localtime(request.start).date()
        last = timezone.localtime(request.end).date()
        if request.data_type in RANGES:
            return self._range(credentials, request.data_type, first, last)
        if request.data_type in DAYS:
            day = date.fromisoformat(request.cursor) if request.cursor else first
            return self._day(credentials, request.data_type, day, last)
        if request.data_type == "activities":
            return self._activities(credentials, first, last, int(request.cursor or 0))
        raise InvalidResponse(gettext_noop("this data type is no longer available"))

    def _range(self, credentials: dict, data_type: str, first: date, last: date) -> Page:
        path, style, field = RANGES[data_type]
        start, end = first.isoformat(), last.isoformat()
        if style == "path":
            data = self._get(credentials, path.format(start=start, end=end))
        else:
            data = self._get(credentials, path, {"startDate": start, "endDate": end})
        if data is None:
            return Page(records=[])
        items = data.get(field) if field and isinstance(data, dict) else data
        if not isinstance(items, list):
            raise InvalidResponse(gettext_noop("invalid page"))
        records = []
        for item in items:
            if not isinstance(item, dict):
                raise InvalidResponse(gettext_noop("invalid page"))
            if not has_data(item):
                continue
            day = self._day_of(data_type, item)
            records.append(Record(key=day, payload=item, occurred_at=self._start_of(item)))
        return Page(records=records, account_id=_account_id(*items, data if isinstance(data, dict) else None))

    @staticmethod
    def _day_of(data_type: str, item: dict) -> str:
        day = item.get("calendarDate") or item.get("date")
        if day is None and isinstance(item.get("sleepNeed"), dict):
            # A night without recorded sleep has no calendarDate, only the
            # sleep need (and naps) for that day; measured: both always agree.
            day = item["sleepNeed"].get("calendarDate")
        if data_type == "vo2max":  # {"generic": {...}, "cycling": {...}}, each with its date
            day = next(
                (v.get("calendarDate") for v in item.values() if isinstance(v, dict) and v.get("calendarDate")), None
            )
        if not isinstance(day, str):
            raise InvalidResponse(gettext_noop("record without a valid key"))
        try:
            date.fromisoformat(day)
        except ValueError:
            raise InvalidResponse(gettext_noop("record without a valid key")) from None
        return day

    @staticmethod
    def _start_of(item: dict) -> datetime | None:
        for field in ("sleepStartTimestampGMT", "startTimestampGMT", "startTimeGMT"):
            moment = _gmt(item.get(field))
            if moment is not None:
                return moment
        return None

    def _day(self, credentials: dict, data_type: str, day: date, last: date) -> Page:
        path, style = DAYS[data_type]
        if style == "path":
            data = self._get(credentials, path.format(day=day.isoformat()))
        else:
            data = self._get(credentials, path, {"date": day.isoformat()})
        records = []
        if data is not None:
            if not isinstance(data, dict):
                raise InvalidResponse(gettext_noop("invalid page"))
            if has_data(data):
                records.append(Record(key=day.isoformat(), payload=data, occurred_at=self._start_of(data)))
        more = day < last
        return Page(
            records=records,
            cursor=(day + timedelta(days=1)).isoformat() if more else None,
            has_more=more,
            account_id=_account_id(data) if isinstance(data, dict) else None,
        )

    def _activities(self, credentials: dict, first: date, last: date, offset: int) -> Page:
        data = self._get(
            credentials,
            ACTIVITIES,
            {
                "start": offset,
                "limit": ACTIVITY_PAGE_SIZE,
                "startDate": first.isoformat(),
                "endDate": last.isoformat(),
            },
        )
        data = [] if data is None else data
        if not isinstance(data, list):
            raise InvalidResponse(gettext_noop("invalid page"))
        records = []
        for item in data:
            if not isinstance(item, dict):
                raise InvalidResponse(gettext_noop("invalid page"))
            key = item.get("activityId")
            if not isinstance(key, (int, str)) or isinstance(key, bool) or not str(key):
                raise InvalidResponse(gettext_noop("record without a valid key"))
            records.append(Record(key=str(key), payload=item, occurred_at=self._start_of(item)))
        more = len(data) == ACTIVITY_PAGE_SIZE
        return Page(
            records=records,
            cursor=offset + len(data) if more else None,
            has_more=more,
            account_id=_account_id(*data),
        )
