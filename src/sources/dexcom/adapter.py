"""
Dexcom (Zielgruppen Z11, ADR-0133): continuous glucose values through Dexcom's official API (OAuth 2.0, API v3).
Built and tested only against the sandbox with simulated data (developer.dexcom.com); more than five users need a
review by Dexcom (Ben, section 4.3). Installed only with KINDLY_GLUCOSE and a client id.

* Connecting: the person is sent to Dexcom's consent page; the worker exchanges the code for an access token
  (two hours) and a refresh token, and renews the access token before each fetch when it has run out.
* Fetching: estimated glucose values (EGVs) by time window, at most 30 days per request. One record per day:
  {"day", "unit": "mg/dL", "values": [["HH:MM", value]]} by the device's display time.
"""

from __future__ import annotations

import time
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlencode

import httpx
from django.conf import settings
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
    SourceError,
    TransientError,
)

SCOPE = "offline_access"
TIMEOUT = httpx.Timeout(20.0)
WINDOW = timedelta(days=29)
RENEW_BEFORE = 300  # seconds before the access token runs out


def _base() -> str:
    return settings.KINDLY_DEXCOM_BASE_URL.rstrip("/")


class DexcomAdapter(Adapter):
    source = "dexcom"
    label = "Dexcom"
    summary = _("Glucose sensor: your glucose course (Dexcom, official interface)")
    version = "1"
    oauth = True
    credential_fields: dict[str, str] = {}
    data_types = {
        "egvs": DataType(
            "egvs",
            _("Glucose"),
            Capabilities(time_window=WINDOW),
            domains=("glucose",),
            overlap=timedelta(days=1),
            description=_("Your glucose course from the sensor, about every five minutes, per day."),
        ),
    }
    rate_limit = (60, 60.0)

    def __init__(self, transport: httpx.BaseTransport | None = None, now=time.time):
        super().__init__()
        self._client = net.client(timeout=TIMEOUT, transport=transport, headers={"User-Agent": "kindly/1"})
        self._now = now

    # -- OAuth --

    def authorize_url(self, redirect_uri: str, state: str) -> str:
        return f"{_base()}/v2/oauth2/login?" + urlencode(
            {
                "client_id": settings.KINDLY_DEXCOM_CLIENT_ID,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": SCOPE,
                "state": state,
            }
        )

    def _secret(self) -> tuple[str, str]:
        client_id = getattr(settings, "KINDLY_DEXCOM_CLIENT_ID", "")
        secret = getattr(settings, "KINDLY_DEXCOM_CLIENT_SECRET", "")
        if not client_id or not secret:
            raise SourceError(gettext_noop("this source is not set up on this server"))
        return client_id, secret

    def _token(self, form: dict) -> dict:
        client_id, secret = self._secret()
        self.throttle()
        try:
            response = self._client.post(
                f"{_base()}/v2/oauth2/token", data={**form, "client_id": client_id, "client_secret": secret}
            )
        except httpx.TransportError:
            raise TransientError(gettext_noop("the source could not be reached")) from None
        if response.status_code in (400, 401):
            raise AuthError(
                gettext_noop("the access was withdrawn at the source; please connect again"),
                detail=f"HTTP {response.status_code}",
            )
        if response.status_code != 200:
            raise TransientError(
                gettext_noop("the source reported a temporary problem"), detail=f"HTTP {response.status_code}"
            )
        try:
            data = response.json()
        except ValueError:
            raise InvalidResponse(gettext_noop("the source did not answer with JSON")) from None
        access, refresh = data.get("access_token"), data.get("refresh_token")
        if not isinstance(access, str) or not access or not isinstance(refresh, str) or not refresh:
            raise AuthError(gettext_noop("the source did not confirm the access; please connect again"))
        expires = data.get("expires_in") if isinstance(data.get("expires_in"), int) else 7200
        return {"access_token": access, "refresh_token": refresh, "expires_at": int(self._now()) + expires}

    def _fresh(self, credentials: dict) -> tuple[dict, bool]:
        """The credentials with a valid access token; True when they were renewed (the worker stores them)."""
        if credentials.get("expires_at", 0) - RENEW_BEFORE > self._now():
            return credentials, False
        if not credentials.get("refresh_token"):
            raise AuthError(gettext_noop("no key stored"))
        return {
            **credentials,
            **self._token({"grant_type": "refresh_token", "refresh_token": credentials["refresh_token"]}),
        }, True

    # -- Adapter interface --

    def verify(self, credentials: dict) -> AccountInfo:
        if "access_token" not in credentials:
            code, redirect_uri = credentials.get("code"), credentials.get("redirect_uri")
            if not isinstance(code, str) or not code:
                raise AuthError(gettext_noop("no key stored"))
            fresh = self._token(
                {"grant_type": "authorization_code", "code": code, "redirect_uri": str(redirect_uri or "")}
            )
            return AccountInfo(external_id="self", credentials=fresh)
        return AccountInfo(external_id="self")

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        if request.data_type != "egvs":
            raise InvalidResponse(gettext_noop("this data type is no longer available"))
        credentials, renewed = self._fresh(credentials)
        end = request.end or datetime.now(UTC)
        start = request.start or end - WINDOW
        params = {"startDate": start.strftime("%Y-%m-%dT%H:%M:%S"), "endDate": end.strftime("%Y-%m-%dT%H:%M:%S")}
        self.throttle()
        try:
            response = self._client.get(
                f"{_base()}/v3/users/self/egvs",
                params=params,
                headers={"Authorization": f"Bearer {credentials['access_token']}"},
            )
        except httpx.TransportError:
            raise TransientError(gettext_noop("the source could not be reached")) from None
        if response.status_code == 401:
            raise AuthError(
                gettext_noop("the access was withdrawn at the source; please connect again"), detail="HTTP 401"
            )
        if response.status_code == 429:
            raise RateLimited(retry_after=3600)
        if response.status_code >= 500:
            raise TransientError(
                gettext_noop("the source reported a temporary problem"), detail=f"HTTP {response.status_code}"
            )
        if response.status_code != 200:
            raise InvalidResponse(
                gettext_noop("the source answered with an unexpected status"), detail=f"HTTP {response.status_code}"
            )
        try:
            data = response.json()
        except ValueError:
            raise InvalidResponse(gettext_noop("the source did not answer with JSON")) from None
        days: dict = defaultdict(dict)
        for item in data.get("records") or [] if isinstance(data, dict) else []:
            value, shown = item.get("value"), item.get("displayTime") or ""
            if not isinstance(value, (int, float)) or isinstance(value, bool) or len(shown) < 16:
                continue
            try:
                day = date.fromisoformat(shown[:10])
            except ValueError:
                continue
            days[day][shown[11:16]] = value
        records = [
            Record(
                key=day.isoformat(),
                payload={"day": day.isoformat(), "unit": "mg/dL", "values": [list(v) for v in sorted(values.items())]},
            )
            for day, values in sorted(days.items())
        ]
        return Page(records=records, account_id="self", credentials=credentials if renewed else None)
