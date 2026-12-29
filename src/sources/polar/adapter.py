"""
Polar (ADR-0097) via AccessLink v3 (polar.com/accesslink-api), with kindly's
own client at Polar and the person's consent (OAuth 2).

Connecting: the person chooses how far back to import and is sent to Polar's
consent page (``authorize_url``). Polar sends them back with a one-time code,
which the web process stores encrypted. The worker exchanges it for an access
token (client id and secret, Basic auth) and registers the person with
kindly's client; only then does Polar hand out data. The token does not
expire unless the person or kindly revokes it. The code is valid once, for
ten minutes: once exchanged, ``verify`` never fails, so a code is never sent
twice (Polar would then revoke all tokens). A registration that failed is
repeated before the next fetch (409: already registered).

Data (the non-transactional endpoints; the transactional ones are deprecated):

* sleep, nightly_recharge: Polar lists the last 28 days, nothing older.
* exercises: the trainings uploaded in the last 30 days, but only those
  uploaded after the person connected kindly (Polar's rule).
* activities, cardio_load: daily values by date range, at most 28 days per
  request; activities reach back 365 days.
* physical_info: weight, VO2max and the like as set in Polar Flow; one record
  per change.

Not fetched: route (GPS) and samples of the trainings, continuous heart rate,
SleepWise, skin temperature, ECG and SpO2. They are fine-grained, rarely
available, or would need clear medical interpretation; they can follow.

Rate limits per client: 500 + 20 x users per 15 minutes, 5000 + 100 x users
per day. HTTP 429 without Retry-After: wait for the 15-minute window.
"""

from __future__ import annotations

import time
from datetime import UTC, date, datetime, timedelta
from datetime import timezone as fixed_offset
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import httpx
from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from core import net

from .. import keys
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
    SourceError,
    TransientError,
)

AUTHORIZE_URL = "https://flow.polar.com/oauth2/authorization"
TOKEN_URL = "https://polarremote.com/v2/oauth2/token"
BASE_URL = "https://www.polaraccesslink.com"
SCOPE = "accesslink.read_all"
TIMEOUT = httpx.Timeout(20.0)
RETRY_DELAYS = (1.0, 3.0)
WINDOW = timedelta(days=27)  # from and to are both included: at most 28 days per request
ACTIVITY_REACH = 365  # days back Polar accepts for daily activity
LISTED = timedelta(days=28)
TZ = ZoneInfo(settings.TIME_ZONE)


def _iso(value: date) -> str:
    return value.isoformat()


def _local_time(value, offset_minutes) -> datetime | None:
    """Polar's local start time without offset, plus the offset in minutes."""
    if not isinstance(value, str):
        return None
    parsed = parse_datetime(value)
    if parsed is None:
        return None
    if timezone.is_aware(parsed):
        return parsed
    if isinstance(offset_minutes, int) and not isinstance(offset_minutes, bool):
        return parsed.replace(tzinfo=fixed_offset(timedelta(minutes=offset_minutes)))
    return parsed.replace(tzinfo=TZ)


def _day_start(day: date) -> datetime:
    return datetime.combine(day, datetime.min.time(), TZ).astimezone(UTC)


class PolarAdapter(Adapter):
    source = "polar"
    label = "Polar"
    summary = _("Watch: sleep, nightly recharge, activity and trainings (Polar Flow)")
    version = "1"
    oauth = True
    credential_fields: dict[str, str] = {}
    data_types = {
        "sleep": DataType(
            "sleep",
            _("Sleep"),
            Capabilities(full_list=True),
            domains=("sleep",),
            listed_back=LISTED,
            description=_(
                "Your nights: duration, sleep stages, interruptions and Polar's sleep score. "
                "Polar keeps the last 28 days ready; %(brand)s keeps them for good."
            ),
        ),
        "nightly_recharge": DataType(
            "nightly_recharge",
            _("Nightly Recharge"),
            Capabilities(full_list=True),
            domains=("sleep", "vitals"),
            listed_back=LISTED,
            description=_(
                "How well you recovered at night: heart rate, heart rate "
                "variability (HRV), breathing rate and Polar's recovery status."
            ),
        ),
        "activities": DataType(
            "activities",
            _("Daily activity"),
            Capabilities(time_window=WINDOW),
            domains=("activity",),
            overlap=timedelta(days=2),
            description=_("Per day: steps, distance, calories and active time."),
        ),
        "exercises": DataType(
            "exercises",
            _("Trainings"),
            Capabilities(full_list=True),
            domains=("training",),
            listed_back=timedelta(days=30),
            description=_(
                "Your trainings: sport, duration, distance, heart rate, time in the heart "
                "rate zones and training load. Without the route. Only trainings "
                "recorded after you connected %(brand)s (Polar's rule)."
            ),
        ),
        "cardio_load": DataType(
            "cardio_load",
            _("Cardio load"),
            Capabilities(time_window=WINDOW),
            domains=("training",),
            overlap=timedelta(days=2),
            description=_("Per day: Polar's cardio load, your current strain and tolerance."),
        ),
        "physical_info": DataType(
            "physical_info",
            _("Body settings"),
            Capabilities(full_list=True),
            domains=("body",),
            listed_back=timedelta(0),
            description=_("Weight, VO2max and heart rate limits as set in Polar Flow."),
        ),
    }
    # Polar allows at least 500 requests per 15 minutes for the whole client.
    rate_limit = (450, 900.0)

    def configured(self) -> bool:
        return bool(keys.value("polar_client_id"))  # kindly's app there, from the administration or the environment

    def __init__(self, transport: httpx.BaseTransport | None = None, sleep=time.sleep, today=None):
        super().__init__()
        self._client = net.client(
            timeout=TIMEOUT, transport=transport, headers={"Accept": "application/json", "User-Agent": "kindly/1"}
        )
        self._sleep = sleep
        self._today = today or timezone.localdate

    # -- OAuth --

    def authorize_url(self, redirect_uri: str, state: str) -> str:
        return (
            AUTHORIZE_URL
            + "?"
            + urlencode(
                {
                    "response_type": "code",
                    "client_id": keys.value("polar_client_id"),
                    "redirect_uri": redirect_uri,
                    "scope": SCOPE,
                    "state": state,
                }
            )
        )

    def _client_auth(self) -> tuple[str, str]:
        client_id = keys.value("polar_client_id")
        secret = keys.secret("polar_client_secret")
        if not client_id or not secret:
            raise SourceError(gettext_noop("this source is not set up on this server"))
        return client_id, secret

    def _exchange(self, code: str, redirect_uri: str) -> dict:
        """Code for token, exactly once (a second attempt would revoke all tokens)."""
        self.throttle()
        try:
            response = self._client.post(
                TOKEN_URL,
                auth=self._client_auth(),
                data={"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri},
                headers={"Accept": "application/json;charset=UTF-8"},
            )
        except httpx.TransportError:
            raise AuthError(gettext_noop("the source could not be reached; please connect again")) from None
        if response.status_code != 200:
            raise AuthError(
                gettext_noop("the source did not confirm the access; please connect again"),
                detail=f"HTTP {response.status_code}",
            )
        try:
            data = response.json()
        except ValueError:
            raise AuthError(gettext_noop("the source did not confirm the access; please connect again")) from None
        token, user = (data.get("access_token"), data.get("x_user_id")) if isinstance(data, dict) else (None, None)
        if not isinstance(token, str) or not token or not isinstance(user, int) or isinstance(user, bool):
            raise AuthError(gettext_noop("the source did not confirm the access; please connect again"))
        return {"access_token": token, "user_id": user, "registered": False}

    # -- HTTP --

    def _request(self, credentials: dict, method: str, path: str, params=None, body=None, accept_missing=False):
        token = credentials.get("access_token")
        if not isinstance(token, str) or not token:
            raise AuthError(gettext_noop("no key stored"))
        error: Exception = TransientError(gettext_noop("the source could not be reached"))
        for attempt in range(len(RETRY_DELAYS) + 1):
            self.throttle()
            try:
                response = self._client.request(
                    method, BASE_URL + path, params=params, json=body, headers={"Authorization": f"Bearer {token}"}
                )
            except httpx.TransportError:
                error = TransientError(gettext_noop("the source could not be reached"))
            else:
                status = response.status_code
                if status == 401:
                    raise AuthError(
                        gettext_noop("the access was withdrawn at the source; please connect again"), detail="HTTP 401"
                    )
                if status == 403:
                    raise AuthError(
                        gettext_noop("please accept Polar's data sharing consents in Polar Flow"), detail="HTTP 403"
                    )
                if status == 429:
                    raise RateLimited(retry_after=900)
                if status in (204, 404) and accept_missing:
                    return None
                if status == 409 and method == "POST":
                    return None  # already registered
                if status >= 500:
                    error = TransientError(
                        gettext_noop("the source reported a temporary problem"), detail=f"HTTP {status}"
                    )
                elif status not in (200, 201):
                    raise InvalidResponse(
                        gettext_noop("the source answered with an unexpected status"), detail=f"HTTP {status}"
                    )
                else:
                    try:
                        return response.json()
                    except ValueError:
                        raise InvalidResponse(gettext_noop("the source did not answer with JSON")) from None
            if attempt < len(RETRY_DELAYS):
                self._sleep(RETRY_DELAYS[attempt])
        raise error

    def register(self, credentials: dict) -> None:
        """Register the person with kindly's client; Polar's member id is a
        number of its own, never the person's name or address."""
        self._request(credentials, "POST", "/v3/users", body={"member-id": f"kindly-{credentials['user_id']}"})

    # -- Adapter interface --

    def verify(self, credentials: dict) -> AccountInfo:
        if "access_token" not in credentials:
            code, redirect_uri = credentials.get("code"), credentials.get("redirect_uri")
            if not isinstance(code, str) or not code:
                raise AuthError(gettext_noop("no key stored"))
            fresh = self._exchange(code, str(redirect_uri or ""))
            try:
                self.register(fresh)
                fresh["registered"] = True
            except SourceError:
                pass  # tried again before the next fetch; the code is spent, the token must be kept
            return AccountInfo(external_id=str(fresh["user_id"]), credentials=fresh)
        user = credentials.get("user_id")
        if not isinstance(user, int):
            raise AuthError(gettext_noop("no key stored"))
        return AccountInfo(external_id=str(user))

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        changed = None
        if not credentials.get("registered"):
            self.register(credentials)  # 409 when it worked before
            changed = {**credentials, "registered": True}  # stored by the worker: once is enough (IMP-09)
        account = str(credentials.get("user_id", ""))
        kind = request.data_type
        if kind == "sleep":
            data = self._request(credentials, "GET", "/v3/users/sleep") or {}
            records = [self._dated(n, "date") for n in self._list(data, "nights")]
        elif kind == "nightly_recharge":
            data = self._request(credentials, "GET", "/v3/users/nightly-recharge") or {}
            records = [self._dated(n, "date") for n in self._list(data, "recharges")]
        elif kind == "exercises":
            data = self._request(credentials, "GET", "/v3/exercises", params={"zones": "true"}) or []
            records = [self._exercise(e) for e in self._list(data)]
        elif kind == "physical_info":
            data = self._request(credentials, "GET", "/v3/users/physical-info", accept_missing=True)
            records = [self._physical(data)] if isinstance(data, dict) and data else []
        elif kind in ("activities", "cardio_load"):
            records = self._window(credentials, kind, request)
        else:
            raise InvalidResponse(gettext_noop("this data type is no longer available"))
        return Page(records=[r for r in records if r is not None], account_id=account, credentials=changed)

    # -- data --

    @staticmethod
    def _list(data, field: str | None = None) -> list:
        items = data.get(field) if field and isinstance(data, dict) else data
        if items is None:
            return []
        if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
            raise InvalidResponse(gettext_noop("invalid page"))
        return items

    @staticmethod
    def _dated(item: dict, field: str) -> Record | None:
        try:
            day = date.fromisoformat(str(item.get(field, ""))[:10])
        except ValueError:
            return None
        return Record(key=day.isoformat(), payload=item, occurred_at=_day_start(day), occurred_tz=settings.TIME_ZONE)

    @staticmethod
    def _exercise(item: dict) -> Record:
        key = item.get("id")
        if not isinstance(key, (str, int)) or isinstance(key, bool) or not str(key):
            raise InvalidResponse(gettext_noop("record without a valid key"))
        start = _local_time(item.get("start_time"), item.get("start_time_utc_offset"))
        kept = {k: v for k, v in item.items() if k not in ("route", "samples")}  # no GPS track
        return Record(key=str(key), payload=kept, occurred_at=start.astimezone(UTC) if start else None)

    @staticmethod
    def _physical(item: dict) -> Record | None:
        moment = parse_datetime(str(item.get("modified") or item.get("created") or ""))
        if moment is None:
            return None
        if timezone.is_naive(moment):
            moment = moment.replace(tzinfo=UTC)
        return Record(key=moment.date().isoformat(), payload=item, occurred_at=moment)

    def _window(self, credentials: dict, kind: str, request: FetchRequest) -> list[Record]:
        today = self._today()
        first = request.start.astimezone(TZ).date()
        last = min(request.end.astimezone(TZ).date(), today)
        if kind == "activities":
            first = max(first, today - timedelta(days=ACTIVITY_REACH - 1))
        if first > last:
            return []
        if kind == "activities":
            data = self._request(
                credentials, "GET", "/v3/users/activities", params={"from": _iso(first), "to": _iso(last)}
            )
            return [self._dated(a, "start_time") for a in self._list(data)]
        data = self._request(
            credentials, "GET", "/v3/users/cardio-load/date", params={"from": _iso(first), "to": _iso(last)}
        )
        return [
            self._dated(d, "date")
            for d in self._list(data)
            if d.get("cardio_load_status") != "LOAD_STATUS_NOT_AVAILABLE"
        ]
