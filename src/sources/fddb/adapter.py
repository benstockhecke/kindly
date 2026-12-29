"""
fddb adapter (food diary), ADR-0038. fddb offers no interface for
programs: the worker signs in with the person's user name and password
like a browser and reads the diary page of each day (sources/fddb/page.py).
Findings: docs/quellen/fddb.md.

Optional and at the person's own risk: fddb's terms forbid "scripts beyond
the provided functions"; fddb may block the account, and a change of the
page stops the import until kindly is adapted. The connect page says so,
and nothing is fetched without the person's explicit consent.

Protecting the sign-in (ADR-0038, ADR-0006):

* stored only encrypted for the worker (HPKE, bound to person and
  connection); the web process can encrypt but never decrypt;
* sent only to https://fddb.info, never following a redirect (the password
  and the session cookie cannot be led to another host);
* the session cookie lives only in the worker's memory, never stored;
* nothing of a request or page is logged, errors carry only a status code;
* the account is recognised by a hash of the user name, not the name.

Polite: one page every 2 seconds, recent days again for two days (entries
are often added later), the running day counts only once it is over
(analysis.features.RUNNING_DAY_MAPPERS).
"""

from __future__ import annotations

import hashlib
import logging
import time
from datetime import UTC, date, datetime, timedelta
from datetime import time as clock
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import httpx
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
    Record,
    TransientError,
)
from . import page

BASE_URL = "https://fddb.info"
LOGIN_PATH = "/db/i18n/account/?lang=en&action=login"
DIARY_PATH = "/db/i18n/myday20/?lang=en&p={start}&q={end}"
FDDB_TZ = ZoneInfo("Europe/Berlin")  # fddb's days are German days
TIMEOUT = httpx.Timeout(30.0)
FORMAT = 1  # of the stored payload

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


class SessionLost(TransientError):
    """fddb took the sign-in, but its diary showed no session (request, 2026-12-18: "der fddb Abruf ist noch immer
    gestört"). Not a refused password: tried again later with growing pauses. As an AuthError it stopped every
    fetch until the person checked the connection by hand, and the stop outlived the cause."""


def day_window(day: date) -> tuple[int, int]:
    """fddb's diary asks for a day as two moments in seconds: from 02:00 of
    the day to one second before 02:00 of the next (German time), which
    keeps the day right on both sides of a change of the clocks."""

    def start(d):
        return int((datetime.combine(d, clock(0), tzinfo=FDDB_TZ) + timedelta(hours=2)).timestamp())

    return start(day), start(day + timedelta(days=1)) - 1


def account_id(username: str) -> str:
    """The account, recognised without storing its name."""
    return "u-" + hashlib.sha256(f"kindly/fddb/{username.strip().lower()}".encode()).hexdigest()[:32]


class FddbAdapter(Adapter):
    source = "fddb"
    label = _("fddb (food diary)")
    summary = _("Food diary: what you ate and drank, with energy and nutrients")
    version = "1"
    credential_fields = {"username": _("fddb user name or email address"), "password": _("fddb password")}
    # Shown as text (the others as hidden password fields).
    credential_plain = ("username",)
    risk_notice = True
    short_label = "fddb"
    data_types = {
        "diary": DataType(
            "diary",
            _("Food diary"),
            Capabilities(time_window=timedelta(days=7)),
            domains=("nutrition",),
            overlap=timedelta(days=2),
            description=_(
                "Every entry of your fddb diary (name, amount, time, meal) with energy, fat, carbohydrates "
                "and protein; per day also sugar, fibre, alcohol and salt."
            ),
        ),
    }
    rate_limit = (1, 2.0)

    def __init__(self, transport: httpx.BaseTransport | None = None, sleep=time.sleep):
        super().__init__()
        self._transport, self._sleep = transport, sleep
        self._client: httpx.Client | None = None
        self._account: str | None = None
        self._login_note = ""  # how the last sign-in went, without anything personal: for an error's detail

    # -- session --

    def _new_client(self) -> httpx.Client:
        return net.client(
            base_url=BASE_URL,
            timeout=TIMEOUT,
            transport=self._transport,
            follow_redirects=False,
            headers={"User-Agent": "kindly/1 (personal health diary; reads the own fddb diary)"},
        )

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        self.throttle()
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.TransportError:
            raise TransientError(gettext_noop("the source could not be reached")) from None
        if response.status_code == 429:
            raise TransientError(gettext_noop("the source asked to slow down"), detail="HTTP 429")
        if response.status_code >= 500:
            raise TransientError(
                gettext_noop("the source reported a temporary problem"), detail=f"HTTP {response.status_code}"
            )
        if response.status_code in (401, 403):
            raise AuthError(
                gettext_noop("the source refused access; the account may be blocked"),
                detail=f"HTTP {response.status_code}",
            )
        return response

    def _sign_in(self, credentials: dict) -> None:
        username, password = credentials.get("username", ""), credentials.get("password", "")
        if not username or not password:
            raise AuthError(gettext_noop("no user name or password stored"))
        if self._client is not None:
            self._client.close()
        self._client = self._new_client()
        self._request("GET", "/db/i18n/account/?lang=en")  # starts fddb's session
        response = self._request(
            "POST",
            LOGIN_PATH,
            # returnurl: the form has it since fddb's new page (seen 2026-12-14), sent empty as the browser does
            data={"loginemailorusername": username, "loginpassword": password, "returnurl": ""},
        )
        where = urlsplit(response.headers.get("location", "")).path[:30]  # never its query
        landed = self._land(response)
        cookies = ",".join(sorted({c.name[:12] for c in self._client.cookies.jar}))[:30]  # names, never values
        self._login_note = (
            f"login {response.status_code}{' ' + where if where else ''}{landed}; cookies {cookies or '-'}"
        )
        if response.status_code not in (200, 302, 303):
            self._client.close()
            self._client = None
            raise AuthError(
                gettext_noop("signing in to the source did not work"), detail=f"HTTP {response.status_code}"
            )
        # fddb answers a refused sign-in with its form and an error box (seen 2026-12-13): say so plainly, so a
        # refused password is told apart from a session that is lost afterwards (Ben: "FDDB schlägt wiederkehrend fehl")
        # An accepted sign-in leads on (302); its form again means refused, with or without the error box.
        text = response.text if response.status_code == 200 else ""
        if "loginpassword" in text:
            self._client.close()
            self._client = None
            raise AuthError(gettext_noop("fddb refused the sign-in and showed its sign-in form again"), detail="login")
        # Whether it worked shows on the next page: it offers to sign out (page.signed_in).
        self._account = credentials["username"]

    def _land(self, response: httpx.Response) -> str:
        """Open the page the sign-in leads to, as a browser does: fddb may finish the session there (2026-12-15:
        it leads to "//db/i18n/account/"). Only on fddb.info, only its path, never a second hop."""
        if response.status_code not in (302, 303):
            return ""
        target = urlsplit(response.headers.get("location", ""))
        if (target.scheme, target.netloc) not in (("https", "fddb.info"), ("", "")):
            return " (elsewhere, not followed)"
        path = "/" + target.path.lstrip("/")  # "https://fddb.info//db/..." has a doubled slash
        if path == "/":
            return ""
        landed = self._request("GET", path + "?lang=en")
        return f" -> {landed.status_code}"

    def _diary(self, credentials: dict, day: date) -> dict:
        start, end = day_window(day)
        for attempt in (1, 2):
            if self._client is None or self._account != credentials.get("username"):
                self._sign_in(credentials)
            response = self._request("GET", DIARY_PATH.format(start=start, end=end))
            if response.status_code in (301, 302, 303):  # fddb sends a signed-out visitor elsewhere: sign in again
                self._client = None
                if attempt == 2:
                    where = urlsplit(response.headers.get("location", "")).path[:60]  # never its query
                    raise SessionLost(
                        gettext_noop("the sign-in went through, but fddb sent the diary to another page"),
                        detail=where or "redirect",
                    )
                continue
            if response.status_code != 200:
                raise InvalidResponse(
                    gettext_noop("the source answered with an unexpected status"), detail=f"HTTP {response.status_code}"
                )
            try:
                return page.diary(response.text)
            except page.LoggedOut as signed_out:
                self._client = None  # session ended: sign in again, once
                if attempt == 2:
                    # request, 2026-12-14: still failing; the detail says how the sign-in went and what looked signed out
                    raise SessionLost(
                        gettext_noop("the sign-in went through, but the diary showed %(brand)s signed out"),
                        detail=f"{self._login_note}; {signed_out}",
                    ) from None
            except page.PageChanged as error:
                raise InvalidResponse(
                    gettext_noop("the source changed its page; %(brand)s needs an update"), detail=str(error)
                ) from None
        raise SessionLost(gettext_noop("signing in to the source did not work"))

    # -- adapter --

    def verify(self, credentials: dict) -> AccountInfo:
        """Connected once fddb takes the sign-in; a session that does not hold yet is the fetch's to try again
        (a refused password still raises AuthError here)."""
        self._client = None
        try:
            self._diary(credentials, datetime.now(FDDB_TZ).date())
        except SessionLost:
            if self._account != credentials.get("username"):
                raise
        return AccountInfo(external_id=account_id(credentials["username"]))

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        if request.data_type != "diary" or request.start is None or request.end is None:
            raise InvalidResponse(gettext_noop("unknown data type"))
        first = request.start.astimezone(FDDB_TZ).date()
        last = (request.end - timedelta(microseconds=1)).astimezone(FDDB_TZ).date()
        records = []
        day = first
        while day <= last:
            found = self._diary(credentials, day)
            key = day.isoformat()
            if found["entries"] or found["totals"].get("kcal"):
                moment = datetime.combine(day, clock(0), tzinfo=FDDB_TZ).astimezone(UTC)
                records.append(
                    Record(
                        key=key,
                        payload={"format": FORMAT, "day": key, **found},
                        occurred_at=moment,
                        occurred_tz="Europe/Berlin",
                    )
                )
            else:  # nothing (any more) on this day
                records.append(Record(key=key, deleted=True))
            day += timedelta(days=1)
        return Page(records=records, account_id=account_id(credentials["username"]))
