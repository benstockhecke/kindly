"""
Garmin adapter against a synthetic Garmin server (httpx.MockTransport).

The answers follow the structure measured with the structure check against a
live interface (docs/quellen/garmin.md, section 9): field names and types
only; all values are invented. The server enforces the window limits Garmin
enforced in that check, so a too long window fails the test.
"""

import base64
import json
import logging
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from django.utils import timezone

from conftest import source_page, sources_page
from core.rls import subject_context
from sources import registry
from sources.adapters import AuthError, FetchRequest, InvalidResponse, RateLimited, Strategy, TransientError
from sources.garmin.adapter import ACTIVITY_PAGE_SIZE, GarminAdapter, has_data
from sources.models import RawRecord, SourceConnection
from test_sync import connect, records, runs, work

KEY = "GCDC_synthetic-key-0000"
PK = 4242424242
TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)

# Longest window Garmin accepted per endpoint in the structure check (days).
LIMITS = {"sleep": 32, "body_battery": 31, "stress": 28, "hydration": 31}
HISTORY_DAYS = 400  # daily values exist this far back
INTRADAY_DAYS = 60  # values across the day only this far back


def jwt(exp: datetime) -> str:
    def part(data):
        return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")

    return f"{part({'alg': 'RS256'})}.{part({'exp': int(exp.timestamp()), 'iat': 0, 'garmin_guid': 'x'})}.c2ln"


def days(start: str, end: str) -> list[date]:
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    return [first + timedelta(days=n) for n in range((last - first).days + 1)]


def ms(day: date, hour: int = 0) -> int:
    return int(datetime(day.year, day.month, day.day, hour, tzinfo=UTC).timestamp() * 1000)


class FakeGarmin:
    """A tiny synthetic Garmin Connect Personal API."""

    def __init__(self, today: date):
        self.today = today
        self.pk = PK
        self.token_expiry = datetime(2100, 1, 1, tzinfo=UTC)
        self.tokens: list[str] = []
        self.requests: list[httpx.Request] = []
        self.fail_next: list = []
        self.activity_every = 3
        self.key_deleted = False  # the person deleted or replaced the key at Garmin

    # -- what exists --

    def measured(self, day: date) -> bool:
        return self.today - timedelta(days=HISTORY_DAYS) <= day <= self.today

    def intraday(self, day: date) -> bool:
        return self.today - timedelta(days=INTRADAY_DAYS) <= day <= self.today

    def activities(self) -> list[dict]:
        items = []
        for n in range(HISTORY_DAYS):
            day = self.today - timedelta(days=n)
            if n % self.activity_every == 0:
                items.append(
                    {
                        "activityId": 10_000_000 + n,
                        "activityName": "Synthetic Run",
                        "ownerId": self.pk,
                        "startTimeGMT": f"{day.isoformat()} 06:30:00",
                        "startTimeLocal": f"{day.isoformat()} 07:30:00",
                        "activityType": {"typeKey": "running"},
                        "distance": 5000.0 + n,
                    }
                )
        return items  # newest first

    # -- HTTP --

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.fail_next:
            failure = self.fail_next.pop(0)
            if isinstance(failure, Exception):
                raise failure
            if isinstance(failure, httpx.Response):
                return failure
            return httpx.Response(failure, json={"error": "synthetic"})
        path, q = request.url.path, request.url.params
        if path == TOKEN_PATH:
            if self.key_deleted:  # Garmin's answer, without the key's id
                return httpx.Response(
                    404,
                    json={
                        "message": "Personal API Key with ID synthetic does not exist.",
                        "error": "NotFoundException",
                    },
                )
            if request.method != "POST" or request.headers.get("authorization") != f"ApiKey {KEY}":
                return httpx.Response(401, text="")
            token = jwt(self.token_expiry) + str(len(self.tokens))
            self.tokens.append(token)
            return httpx.Response(200, text=token, headers={"content-type": "text/plain"})
        if request.headers.get("authorization") not in {f"Bearer {t}" for t in self.tokens}:
            return httpx.Response(401, json={"error": "invalid token"})
        parts = path.strip("/").split("/")

        def window(name, start, end):
            span = days(start, end)
            if not span:
                return None, httpx.Response(400, json={"error": "end before start"})
            if len(span) > LIMITS.get(name, 400):
                return None, httpx.Response(400, json={"error": "range too long"})
            return [d for d in span if self.measured(d)], None

        if path == "/usersummary-service/v2/dailysummaries":
            span, error = window("daily_summaries", q["startDate"], q["endDate"])
            return error or httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "calendarDate": d.isoformat(),
                            "userProfilePk": self.pk,
                            "uuid": "u",
                            "totalSteps": 8000 + d.day,
                        }
                        for d in span
                    ]
                },
            )
        if path == "/sleep-service/sleep/dailySleepSummariesByDate":
            span, error = window("sleep", q["startDate"], q["endDate"])
            return error or httpx.Response(
                200,
                json=[
                    {
                        "id": ms(d),
                        "calendarDate": d.isoformat(),
                        "userProfilePK": self.pk,
                        "sleepStartTimestampGMT": ms(d - timedelta(days=1), 22),
                        "sleepTimeSeconds": 27000,
                    }
                    for d in span
                ],
            )
        if path == "/wellness-service/wellness/bodyBattery/reports/daily":
            span, error = window("body_battery", q["startDate"], q["endDate"])
            return error or httpx.Response(
                200,
                json=[
                    {
                        "date": d.isoformat(),
                        "startTimestampGMT": f"{(d - timedelta(days=1)).isoformat()}T23:00:00.0",
                        "bodyBatteryValuesArray": [[ms(d, 1), 50]],
                        "charged": 40,
                    }
                    for d in span
                ],
            )
        if parts[:3] in (["usersummary-service", "stats", "stress"], ["usersummary-service", "stats", "hydration"]):
            name = parts[2]
            span, error = window(name, parts[-2], parts[-1])
            if error:
                return error
            if name == "stress":
                return httpx.Response(
                    200, json=[{"calendarDate": d.isoformat(), "values": {"overallStressLevel": 30}} for d in span]
                )
            return httpx.Response(
                200,
                json=[
                    {"calendarDate": d.isoformat(), "valueInML": 1500.0, "goalInML": 2000.0} for d in span if d.day % 2
                ],
            )
        if parts[:3] == ["metrics-service", "metrics", "maxmet"]:
            span, error = window("vo2max", parts[-2], parts[-1])
            return error or httpx.Response(
                200,
                json=[
                    {"generic": {"calendarDate": d.isoformat(), "vo2MaxValue": 48.0}, "cycling": None}
                    for d in span
                    if d.weekday() == 0
                ],
            )
        if path == "/wellness-service/wellness/dailyHeartRate":
            d = date.fromisoformat(q["date"])
            values = [[ms(d, h), 60 + h] for h in range(24)] if self.intraday(d) else None
            return httpx.Response(
                200,
                json={
                    "calendarDate": d.isoformat(),
                    "userProfilePK": self.pk,
                    "heartRateValues": values,
                    "startTimestampGMT": f"{(d - timedelta(days=1)).isoformat()}T23:00:00.0" if values else None,
                    "restingHeartRate": 52 if values else None,
                },
            )
        if parts[:2] == ["hrv-service", "hrv"]:
            d = date.fromisoformat(parts[-1])
            if not self.intraday(d):
                return httpx.Response(204)
            return httpx.Response(
                200,
                json={
                    "userProfilePk": self.pk,
                    "hrvSummary": {"calendarDate": d.isoformat(), "lastNightAvg": 45},
                    "hrvReadings": [{"hrvValue": 40, "readingTimeGMT": f"{d.isoformat()}T02:00:00.0"}],
                },
            )
        if parts[:4] == ["wellness-service", "wellness", "daily", "spo2acclimation"]:
            d = date.fromisoformat(parts[-1])
            return httpx.Response(
                200,
                json={
                    "calendarDate": d.isoformat(),
                    "averageSpO2": 96.0 if self.intraday(d) else None,
                    "spO2HourlyAverages": [[ms(d, 3), 95]] if self.intraday(d) else None,
                },
            )
        if path == "/activitylist-service/activities/search/activities":
            start, limit = int(q.get("start", 0)), int(q.get("limit", 20))
            if limit > 1000:
                return httpx.Response(500)
            items = self.activities()
            if "startDate" in q:
                first, last = q["startDate"], q["endDate"]
                items = [a for a in items if first <= a["startTimeLocal"][:10] <= last]
            return httpx.Response(200, json=items[start : start + limit])
        return httpx.Response(404, json={"error": "not found"})


def adapter_for(server: FakeGarmin, now=lambda: NOW) -> GarminAdapter:
    adapter = GarminAdapter(transport=httpx.MockTransport(server.handle), sleep=lambda s: None, now=now)
    adapter.limiter = None  # the synthetic server does not need protecting
    adapter.server = server
    return adapter


@pytest.fixture
def garmin():
    return adapter_for(FakeGarmin(today=date(2026, 11, 30)))


CREDS = {"api_key": KEY}


def window(adapter, data_type, start: str, end: str, cursor=None):
    to_dt = lambda d: timezone.make_aware(datetime.fromisoformat(d))  # noqa: E731 (local midnight)
    return adapter.fetch(
        CREDS, FetchRequest(data_type, Strategy.TIME_WINDOW, cursor=cursor, start=to_dt(start), end=to_dt(end))
    )


# --- Authentication -------------------------------------------------------------------


def test_verify_exchanges_key_for_token_and_returns_account(garmin):
    assert garmin.verify(CREDS).external_id == str(PK)
    token_request, data_request = garmin.server.requests
    assert token_request.method == "POST" and token_request.url.path == TOKEN_PATH
    assert token_request.headers["authorization"] == f"ApiKey {KEY}"
    assert data_request.headers["authorization"].startswith("Bearer ")
    assert KEY not in str(data_request.headers) and KEY not in str(data_request.url)
    assert data_request.url.params["startDate"] == "2026-11-29"  # yesterday, Berlin


def test_token_is_reused_until_shortly_before_expiry(garmin):
    garmin.verify(CREDS)
    garmin.verify(CREDS)
    assert len(garmin.server.tokens) == 1

    garmin.server.token_expiry = NOW + timedelta(minutes=30)
    fresh = adapter_for(garmin.server)
    fresh.verify(CREDS)
    fresh.verify(CREDS)  # expires within the hour: renewed
    assert len(garmin.server.tokens) == 3


def test_rejected_token_is_renewed_once(garmin):
    garmin.verify(CREDS)
    garmin.server.tokens.clear()  # Garmin revoked the token
    assert garmin.verify(CREDS).external_id == str(PK)
    assert len(garmin.server.tokens) == 1


def test_rejected_key(garmin):
    with pytest.raises(AuthError):
        garmin.verify({"api_key": "GCDC_wrong-synthetic"})


def test_key_deleted_while_token_still_cached(garmin):
    garmin.verify(CREDS)
    # The cached token is rejected, and so is the key when exchanging it again.
    garmin.server.fail_next = [401, 401]
    with pytest.raises(AuthError):
        garmin.verify(CREDS)


def test_deleted_key_is_a_key_problem_with_its_status(garmin):
    garmin.server.key_deleted = True
    with pytest.raises(AuthError) as error:
        garmin.verify(CREDS)
    assert str(error.value) == "the source no longer knows this key" and error.value.detail == "HTTP 404"
    assert "synthetic" not in error.value.detail  # never the source's answer text


def test_account_without_any_summary_uses_heart_rate_answer(garmin):
    garmin.server.today = date(2026, 11, 1)  # nothing measured yesterday
    assert garmin.verify(CREDS).external_id == str(PK)


def test_unusable_token(garmin):
    garmin.server.fail_next = [httpx.Response(200, text="not-a-jwt")]
    with pytest.raises(InvalidResponse):
        garmin.verify(CREDS)


# --- Errors ---------------------------------------------------------------------------


def test_rate_limit_uses_retry_in_seconds(garmin):
    garmin.server.fail_next = [httpx.Response(429, json={"retryInSeconds": 120})]
    with pytest.raises(RateLimited) as error:
        garmin.verify(CREDS)
    assert error.value.retry_after == 120


def test_rate_limit_without_hint(garmin):
    garmin.server.fail_next = [429]
    with pytest.raises(RateLimited) as error:
        garmin.verify(CREDS)
    assert error.value.retry_after == 60


def test_temporary_errors_are_retried(garmin):
    garmin.server.fail_next = [502, httpx.ConnectError("synthetic")]
    assert garmin.verify(CREDS).external_id == str(PK)


def test_persistent_errors_give_up(garmin):
    garmin.server.fail_next = [503, 503, 503]
    with pytest.raises(TransientError):
        garmin.verify(CREDS)


def test_too_long_window_is_an_invalid_response(garmin):
    with pytest.raises(InvalidResponse):
        window(garmin, "stress", "2026-10-01", "2026-11-29")  # 60 days, Garmin allows 28


# --- Data -----------------------------------------------------------------------------


def test_range_records_are_keyed_by_day_and_unchanged(garmin):
    page = window(garmin, "sleep", "2026-11-01", "2026-11-08")
    request = garmin.server.requests[-1]
    assert request.url.params["startDate"] == "2026-11-01" and request.url.params["endDate"] == "2026-11-08"
    assert [r.key for r in page.records] == [f"2026-11-0{n}" for n in range(1, 9)]
    record = page.records[0]
    assert record.payload["sleepTimeSeconds"] == 27000  # unchanged
    assert record.occurred_at == datetime(2026, 10, 31, 22, 0, tzinfo=UTC)  # from GMT milliseconds
    assert record.occurred_tz == ""
    assert page.account_id == str(PK) and not page.has_more


def test_night_without_sleep_is_keyed_by_its_sleep_need(garmin):
    garmin.verify(CREDS)
    garmin.server.fail_next = [
        httpx.Response(
            200,
            json=[
                {"calendarDate": "2026-11-01", "sleepTimeSeconds": 25000, "sleepNeed": {"calendarDate": "2026-11-01"}},
                {
                    "deviceRemCapable": True,
                    "retro": False,
                    "sleepNeed": {"calendarDate": "2026-11-02", "baseline": 480},
                },
            ],
        )
    ]
    page = window(garmin, "sleep", "2026-11-01", "2026-11-02")
    assert [r.key for r in page.records] == ["2026-11-01", "2026-11-02"]


def test_dates_in_path_and_vo2max_key(garmin):
    page = window(garmin, "vo2max", "2026-11-01", "2026-11-30")
    assert garmin.server.requests[-1].url.path.endswith("/2026-11-01/2026-11-30")
    assert [r.key for r in page.records] == ["2026-11-02", "2026-11-09", "2026-11-16", "2026-11-23", "2026-11-30"]


def test_body_battery_keyed_by_date_with_gmt_text_time(garmin):
    [record, *_] = window(garmin, "body_battery", "2026-11-10", "2026-11-12").records
    assert record.key == "2026-11-10"
    assert record.occurred_at == datetime(2026, 11, 9, 23, 0, tzinfo=UTC)


def test_day_endpoints_page_through_days(garmin):
    first = window(garmin, "heart_rate", "2026-11-27", "2026-11-29")
    assert [r.key for r in first.records] == ["2026-11-27"] and first.has_more and first.cursor == "2026-11-28"
    last = window(garmin, "heart_rate", "2026-11-27", "2026-11-29", cursor="2026-11-29")
    assert not last.has_more and last.cursor is None
    assert garmin.server.requests[-1].url.params["date"] == "2026-11-29"


def test_days_without_values_are_skipped(garmin):
    old = (date(2026, 11, 30) - timedelta(days=INTRADAY_DAYS + 5)).isoformat()
    assert window(garmin, "heart_rate", old, old).records == []  # answer without values
    assert window(garmin, "hrv", old, old).records == []  # HTTP 204
    assert window(garmin, "spo2", old, old).records == []
    assert window(garmin, "daily_summaries", "2026-12-05", "2026-12-06").records == []  # future


def test_activities_page_by_offset(garmin):
    garmin.server.activity_every = 1
    first = window(garmin, "activities", "2026-06-01", "2026-11-30")
    assert len(first.records) == ACTIVITY_PAGE_SIZE and first.has_more and first.cursor == ACTIVITY_PAGE_SIZE
    second = window(garmin, "activities", "2026-06-01", "2026-11-30", cursor=first.cursor)
    assert len(second.records) == 83 and not second.has_more
    record = first.records[0]
    assert record.key == "10000000" and record.occurred_at == datetime(2026, 11, 30, 6, 30, tzinfo=UTC)
    assert first.account_id == str(PK)


@pytest.mark.parametrize(
    "answer",
    [
        [1, 2],
        [{"calendarDate": "not a date", "values": {"x": 1}}],
        [{"values": {"x": 1}}],
        {"unexpected": "object"},
    ],
)
def test_unusable_answers_reject_the_page(garmin, answer):
    garmin.verify(CREDS)
    garmin.server.fail_next = [httpx.Response(200, json=answer)]
    with pytest.raises(InvalidResponse):
        window(garmin, "stress", "2026-11-01", "2026-11-02")


@pytest.mark.parametrize(
    "value, expected",
    [
        ({"calendarDate": "2026-11-01", "userProfilePK": 1, "heartRateValues": None}, False),
        ({"calendarDate": "2026-11-01", "startTimestampGMT": "2026-11-01T00:00:00.0"}, False),
        ({"calendarDate": "2026-11-01", "restingHeartRate": 50}, True),
        ({"values": {"overallStressLevel": 0}}, True),
        ({"list": [[None]]}, False),
    ],
)
def test_has_data(value, expected):
    assert has_data(value) is expected


# --- Together with the sync logic -----------------------------------------------------


@pytest.fixture
def installed_garmin():
    adapter = adapter_for(FakeGarmin(today=timezone.localdate()), now=timezone.now)
    original = registry.get("garmin")
    registry.register(adapter)
    yield adapter
    registry.register(original)


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


def work_until_done(user, rounds=10):
    for _ in range(rounds):
        work(user)


@pytest.mark.django_db
def test_full_garmin_import(installed_garmin, alice, caplog):
    connect(alice, key=KEY, source="garmin", depth=120)
    with caplog.at_level(logging.DEBUG):
        work()
        work_until_done(alice)
    with subject_context(alice.subject_id):
        from sources.crypto import account_hmac

        assert SourceConnection.objects.get().external_account_id == account_hmac(
            "garmin", str(PK)
        )  # a keyed hash, never the id itself (DA-24)
    assert all(r.status == "success" for r in runs(alice)), [(r.data_type, r.error) for r in runs(alice) if r.error]
    assert {s for s in installed_garmin.data_types} == {r.data_type for r in runs(alice) if r.data_type}

    today = timezone.localdate()
    summaries = records(alice, "daily_summaries")
    assert today.isoformat() in summaries
    assert (today - timedelta(days=119)).isoformat() in summaries  # backfilled to the chosen depth
    heart = records(alice, "heart_rate")
    assert len(heart) == INTRADAY_DAYS + 1  # older days have no values and are skipped
    # The depth is "now minus 120 days" as a point in time; its local day can
    # be one later than today minus 120 when summer time differs (evening).
    first_day = timezone.localtime(timezone.now() - timedelta(days=120)).date()
    assert len(records(alice, "activities")) == len(
        [a for a in installed_garmin.server.activities() if a["startTimeLocal"][:10] >= first_day.isoformat()]
    )
    assert KEY not in caplog.text
    assert not any(t in caplog.text for t in installed_garmin.server.tokens)


@pytest.mark.django_db
def test_repeated_garmin_runs_create_no_duplicates(installed_garmin, alice):
    connect(alice, key=KEY, source="garmin", depth=20)
    work()
    work_until_done(alice, 3)
    with subject_context(alice.subject_id):
        before = RawRecord.objects.count()
    work_until_done(alice, 2)
    with subject_context(alice.subject_id):
        assert RawRecord.objects.count() == before
    # Every run asked only for windows Garmin accepts (the fake answers 400 otherwise).
    assert all(r.status == "success" for r in runs(alice))


@pytest.mark.django_db
def test_garmin_account_change_stops_the_connection(installed_garmin, alice):
    connect(alice, key=KEY, source="garmin", depth=10)
    work()
    installed_garmin.server.pk = 1111
    work(alice)
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.get().status == "needs_attention"


@pytest.mark.django_db
def test_deleted_key_pauses_fetching_and_says_what_to_do(installed_garmin, alice, client):

    from conftest import login
    from sources.models import SyncState

    connect(alice, key=KEY, source="garmin", depth=10)
    work()
    work_until_done(alice, 2)
    installed_garmin.server.key_deleted = True
    installed_garmin._tokens.clear()
    work(alice)
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.get().status == "needs_attention"
        failed = SyncState.objects.exclude(last_error="")
        assert failed.exists() and {(s.last_error_kind, s.last_error_detail) for s in failed} == {("auth", "HTTP 404")}
    login(client, "alice@example.com")
    overview = sources_page(client)
    assert "module--attention" in overview and "Braucht deine Aufmerksamkeit" in overview
    page = source_page(client, "garmin")
    assert page.count('class="callout callout--problem"') == 1  # one message, not one per data type
    assert "kennt diesen Schlüssel nicht mehr" in page and "HTTP 404" in page and "Schlüssel ändern" in page
    assert "Nächster Versuch" not in page  # paused until the key works again


# --- Structure check (probe_garmin) ---------------------------------------------------


def test_probe_prints_structure_but_never_values(garmin):
    from sources.garmin.probe import Probe

    lines = []
    probe = Probe(
        KEY,
        lines.append,
        today=date(2026, 11, 30),
        transport=httpx.MockTransport(garmin.server.handle),
        sleep=lambda s: None,
    )
    probe.run()
    output = "\n".join(lines)
    assert "heartRateValues[][]: int" in output
    assert "data[].userProfilePk: int" in output
    assert "Gültigkeit (exp - iat)" in output
    for secret_or_value in [KEY, str(PK), "Synthetic", "2026-11", "8029", "10000000", *garmin.server.tokens]:
        assert secret_or_value not in output, secret_or_value


def test_probe_command_refuses_without_terminal():
    from django.core.management import CommandError, call_command

    with pytest.raises(CommandError, match="interactive"):
        call_command("probe_garmin")
