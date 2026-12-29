"""
Demo source: deterministic, purely synthetic data for development.

It needs no network access and exists to walk through the whole path
(connect, verify, import, status) without any real account. Enabled with
KINDLY_DEMO_SOURCE=true; never in production.

* Credential: any key starting with "demo-". The account id is derived
  from the key, so entering a different key looks like a different account.
* "steps": one record per day, fetched by time window (max. 30 days).
* "workouts": a workout every third day, only as a complete list.
"""

import hashlib
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from ..adapters import (
    AccountInfo,
    Adapter,
    AuthError,
    Capabilities,
    DataType,
    FetchRequest,
    Page,
    Record,
    Strategy,
)

TZ = "Europe/Berlin"
PAGE_SIZE = 50
HISTORY_DAYS = 500


def _number(*parts: str) -> int:
    return int(hashlib.sha256("|".join(parts).encode()).hexdigest()[:8], 16)


class DemoAdapter(Adapter):
    source = "demo"
    label = _("Demo (synthetic)")
    summary = _("Synthetic data for trying %(brand)s out")
    version = "1"
    credential_fields = {"api_key": _("Demo key (starts with “demo-”)")}
    data_types = {
        "steps": DataType(
            "steps",
            _("Steps"),
            Capabilities(time_window=timedelta(days=30)),
            overlap=timedelta(days=2),
            domains=("activity",),
            description=_("Synthetic steps per day."),
        ),
        "workouts": DataType(
            "workouts",
            _("Workouts"),
            Capabilities(full_list=True),
            domains=("training",),
            description=_("Synthetic workouts."),
        ),
    }
    rate_limit = (100, 1.0)

    def __init__(self, today=None):
        super().__init__()
        self._today = today

    def today(self) -> date:
        return self._today() if self._today else datetime.now(ZoneInfo(TZ)).date()

    def verify(self, credentials: dict) -> AccountInfo:
        key = credentials.get("api_key", "")
        if not key.startswith("demo-"):
            raise AuthError(gettext_noop("the key was rejected by the source"))
        return AccountInfo(external_id="demo-" + hashlib.sha256(key.encode()).hexdigest()[:12])

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        self.throttle()
        account = self.verify(credentials).external_id
        if request.strategy == Strategy.TIME_WINDOW and request.data_type == "steps":
            return self._steps(account, request.start, request.end)
        if request.strategy == Strategy.FULL_LIST and request.data_type == "workouts":
            return self._workouts(account, int(request.cursor or 0))
        raise ValueError("unsupported request")

    def _day_start(self, day: date) -> datetime:
        return datetime.combine(day, time(0), ZoneInfo(TZ)).astimezone(UTC)

    def _steps(self, account: str, start: datetime, end: datetime) -> Page:
        records, day = [], start.astimezone(ZoneInfo(TZ)).date()
        oldest = self.today() - timedelta(days=HISTORY_DAYS)
        while self._day_start(day) < end:
            if oldest <= day <= self.today() and self._day_start(day) >= start:
                records.append(
                    Record(
                        key=day.isoformat(),
                        payload={"date": day.isoformat(), "steps": 3000 + _number(account, "steps", str(day)) % 9000},
                        occurred_at=self._day_start(day),
                        occurred_tz=TZ,
                    )
                )
            day += timedelta(days=1)
        return Page(records=records)

    def _workouts(self, account: str, offset: int) -> Page:
        days = [self.today() - timedelta(days=n) for n in range(0, HISTORY_DAYS, 3)]
        chunk = days[offset : offset + PAGE_SIZE]
        records = [
            Record(
                key=f"w-{day.isoformat()}",
                payload={
                    "id": f"w-{day.isoformat()}",
                    "title": ["Push", "Pull", "Legs"][_number(account, str(day)) % 3],
                    "duration_min": 40 + _number(account, "d", str(day)) % 40,
                },
                occurred_at=self._day_start(day) + timedelta(hours=17),
            )
            for day in chunk
        ]
        more = offset + PAGE_SIZE < len(days)
        return Page(records=records, cursor=offset + PAGE_SIZE if more else None, has_more=more)
