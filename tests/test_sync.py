"""
Sync logic, worker and adapter interface (ADR-0005).

A fake source, defined only here, is registered for the tests: it proves that
a new source works without changing the sync logic (acceptance criterion 5).
All data is synthetic.
"""

import logging
from datetime import UTC, datetime, timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from conftest import db_role
from core.rls import subject_context
from sources import crypto, registry, sync
from sources.adapters import (
    AccountInfo,
    Adapter,
    AuthError,
    Capabilities,
    DataType,
    FetchRequest,
    Page,
    RateLimited,
    RateLimiter,
    Record,
    TransientError,
)
from sources.models import ImportRun, RawRecord, SourceConnection, SourceCredential, SyncState

pytestmark = pytest.mark.django_db

KEY = "fake-key-synthetic"


class FakeAdapter(Adapter):
    source = "fake"
    label = "Fake"
    version = "7"

    def __init__(self):
        super().__init__()
        self.data_types = {
            "feed": DataType("feed", "Feed", Capabilities(change_feed=True, full_list=True)),
            "changes": DataType("changes", "Changes", Capabilities(modified_since=True), overlap=timedelta(hours=2)),
            "daily": DataType(
                "daily", "Daily", Capabilities(time_window=timedelta(days=10)), overlap=timedelta(days=1)
            ),
            "items": DataType("items", "Items", Capabilities(full_list=True)),
            "manual": DataType("manual", "Manual", Capabilities(manual_import=True)),
        }
        self.account = "acc-1"
        self.items = {key: {"id": key, "v": 1} for key in "abcde"}
        self.feed: list[Record] = []
        self.daily_value = 1
        self.page_size = 2
        self.error: Exception | None = None
        self.bad_record: Record | None = None
        self.requests: list[FetchRequest] = []

    def verify(self, credentials):
        if credentials.get("api_key") != KEY:
            raise AuthError("the key was rejected by the source")
        return AccountInfo(self.account)

    def fetch(self, credentials, request):
        self.requests.append(request)
        if self.error:
            raise self.error
        offset = int(request.cursor or 0)
        if request.data_type == "feed":
            chunk = self.feed[offset : offset + self.page_size]
            end = offset + len(chunk)
            return Page(chunk, cursor=end, has_more=end < len(self.feed))
        if request.data_type in ("items", "changes"):
            keys = sorted(self.items)
            chunk = [Record(k, self.items[k]) for k in keys[offset : offset + self.page_size]]
            if self.bad_record and offset == 0:
                chunk.append(self.bad_record)
            more = offset + self.page_size < len(keys)
            return Page(chunk, cursor=offset + self.page_size, has_more=more)
        if request.data_type == "daily":
            records, day = [], request.start.replace(hour=0, minute=0, second=0, microsecond=0)
            if day < request.start:
                day += timedelta(days=1)
            while day < request.end:
                records.append(Record(day.date().isoformat(), {"v": self.daily_value}, occurred_at=day))
                day += timedelta(days=1)
            return Page(records)
        raise AssertionError(request)


@pytest.fixture
def fake():
    adapter = FakeAdapter()
    registry.register(adapter)
    yield adapter
    registry.unregister("fake")


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


def connect(user, key=KEY, depth=30, source="fake") -> SourceConnection:
    """What the connect page does, as the web role."""
    with subject_context(user.subject_id):
        conn = SourceConnection.objects.create(subject_id=user.subject_id, source=source, initial_depth_days=depth)
        key_id, ciphertext = crypto.encrypt({"api_key": key}, subject_id=user.subject_id, connection_id=conn.pk)
        SourceCredential.objects.create(
            subject_id=user.subject_id, connection=conn, key_id=key_id, ciphertext=ciphertext
        )
    return conn


def work(user=None):
    """One worker pass, as the worker role. Makes everything due first."""
    with db_role("kindly_worker"):
        if user is not None:
            with subject_context(user.subject_id):
                SyncState.objects.update(next_run_at=timezone.now() - timedelta(seconds=1))
        sync.verify_pending()
        sync.run_due()


def state(user, data_type) -> SyncState:
    with subject_context(user.subject_id):
        return SyncState.objects.get(data_type=data_type)


def records(user, data_type, **filters):
    with subject_context(user.subject_id):
        return {r.source_key: r for r in RawRecord.objects.filter(data_type=data_type, **filters)}


def runs(user, **filters):
    with subject_context(user.subject_id):
        return list(ImportRun.objects.filter(**filters).order_by("pk"))


def only(fake, *data_types):
    for name in list(fake.data_types):
        if name not in data_types:
            del fake.data_types[name]


# --- Verification -----------------------------------------------------------------


def test_verification_activates_connection_and_chooses_strategies(fake, alice):
    connect(alice)
    with db_role("kindly_worker"):
        sync.verify_pending()
    with subject_context(alice.subject_id):
        conn = SourceConnection.objects.get()
        assert conn.status == "active"
        from sources.crypto import account_hmac

        assert conn.external_account_id == account_hmac(
            conn.source, "acc-1"
        )  # a keyed hash, never the id itself (DA-24)
        strategies = dict(SyncState.objects.values_list("data_type", "strategy"))
        daily = SyncState.objects.get(data_type="daily")
    assert strategies == {
        "feed": "change_feed",  # preferred over full_list
        "changes": "modified_since",
        "daily": "time_window",
        "items": "full_list",
    }  # "manual" has no automatic strategy
    assert daily.backfill_target < timezone.now() - timedelta(days=29)
    [run] = runs(alice)
    assert (run.kind, run.status, run.adapter_version) == ("verify", "success", "7")


def test_rejected_key_needs_attention(fake, alice):
    connect(alice, key="wrong-synthetic-key")
    work()
    with subject_context(alice.subject_id):
        conn = SourceConnection.objects.get()
        assert conn.status == "needs_attention"
        assert not SyncState.objects.exists()
    assert runs(alice)[0].status == "failed"


def test_temporary_error_keeps_connection_pending(fake, alice, monkeypatch):
    connect(alice)
    monkeypatch.setattr(fake, "verify", lambda c: (_ for _ in ()).throw(TransientError("timeout")))
    work()
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.get().status == "pending"


# --- Idempotency and import runs (acceptance criterion 2) ---------------------------


def test_repeated_import_creates_no_duplicates(fake, alice):
    only(fake, "items")
    connect(alice)
    work()
    work(alice)
    assert len(records(alice, "items")) == 5
    sync_runs = runs(alice, kind="sync")
    assert [r.status for r in sync_runs] == ["success", "success"]
    assert (sync_runs[0].created, sync_runs[1].created, sync_runs[1].unchanged) == (5, 0, 5)


def test_changed_record_is_updated_in_place(fake, alice):
    only(fake, "items")
    connect(alice)
    work()
    fake.items["a"] = {"id": "a", "v": 2}
    work(alice)
    assert records(alice, "items")["a"].payload == {"id": "a", "v": 2}
    assert runs(alice, kind="sync")[-1].updated == 1


def test_records_of_two_users_stay_separate(fake, alice, make_user):
    only(fake, "items")
    bob = make_user("bob@example.com")
    connect(alice)
    connect(bob)
    work()
    assert len(records(alice, "items")) == 5
    assert len(records(bob, "items")) == 5


# --- Strategies --------------------------------------------------------------------


def test_change_feed_continues_from_stored_position(fake, alice):
    only(fake, "feed")
    fake.feed = [Record("a", {"v": 1}), Record("b", {"v": 1}), Record("c", {"v": 1})]
    connect(alice)
    work()
    assert set(records(alice, "feed")) == {"a", "b", "c"}
    assert state(alice, "feed").cursor == 3

    fake.feed += [Record("a", deleted=True), Record("b", {"v": 2})]
    fake.requests.clear()
    work(alice)
    assert fake.requests[0].cursor == 3  # continues, does not start over
    stored = records(alice, "feed")
    assert stored["a"].deleted_at is not None  # soft delete, row kept
    assert stored["a"].payload == {"v": 1}
    assert stored["b"].payload == {"v": 2}


def test_first_change_feed_run_uses_initial_depth(fake, alice):
    only(fake, "feed")
    connect(alice, depth=90)
    work()
    since = fake.requests[0].since
    assert abs(since - (timezone.now() - timedelta(days=90))) < timedelta(minutes=1)


def test_full_list_marks_deleted_only_after_two_missing_listings(fake, alice):
    only(fake, "items")
    connect(alice)
    work()
    del fake.items["c"]
    work(alice)
    c = records(alice, "items")["c"]
    assert (c.missing_in_full_syncs, c.deleted_at) == (1, None)  # one listing proves nothing
    work(alice)
    assert records(alice, "items")["c"].deleted_at is not None
    assert runs(alice, kind="sync")[-1].deleted == 1

    fake.items["c"] = {"id": "c", "v": 1}  # back at the source
    work(alice)
    c = records(alice, "items")["c"]
    assert (c.missing_in_full_syncs, c.deleted_at) == (0, None)


def test_missing_counter_resets_when_record_reappears(fake, alice):
    only(fake, "items")
    connect(alice)
    work()
    saved = fake.items.pop("c")
    work(alice)
    fake.items["c"] = saved
    work(alice)
    del fake.items["c"]
    work(alice)
    assert records(alice, "items")["c"].deleted_at is None  # not two in a row


def test_empty_listing_is_not_taken_as_deletion(fake, alice):
    only(fake, "items")
    connect(alice)
    work()
    fake.items.clear()
    work(alice)
    work(alice)
    assert all(r.deleted_at is None and r.missing_in_full_syncs == 0 for r in records(alice, "items").values())


def test_modified_since_uses_overlap(fake, alice):
    only(fake, "changes")
    connect(alice)
    work()
    first_complete = state(alice, "changes").complete_until
    fake.requests.clear()
    work(alice)
    assert fake.requests[0].since == first_complete - timedelta(hours=2)


def test_time_window_backfills_in_blocks_and_resumes(fake, alice, monkeypatch):
    only(fake, "daily")
    monkeypatch.setattr(sync, "BACKFILL_BLOCKS_PER_RUN", 1)
    connect(alice, depth=45)
    work()
    first = state(alice, "daily")
    assert not first.initial_import_done
    assert first.next_run_at - timezone.now() < timedelta(minutes=2)  # continues soon
    for _ in range(10):
        if state(alice, "daily").initial_import_done:
            break
        work(alice)
    final = state(alice, "daily")
    assert final.initial_import_done
    for request in fake.requests:
        assert request.end - request.start <= timedelta(days=10)  # source limit respected
    days = records(alice, "daily")
    assert 45 <= len(days) <= 47  # every day once, no duplicates at block borders


def test_time_window_refetches_recent_days(fake, alice):
    only(fake, "daily")
    connect(alice, depth=5)
    work()
    complete = state(alice, "daily").complete_until
    fake.requests.clear()
    fake.daily_value = 2
    work(alice)
    assert fake.requests[0].start == complete - timedelta(days=1)
    assert records(alice, "daily")[timezone.now().date().isoformat()].payload == {"v": 2}


# --- Errors ------------------------------------------------------------------------


def test_invalid_page_stores_nothing_and_keeps_previous_data(fake, alice):
    only(fake, "items")
    connect(alice)
    work()
    fake.items["a"] = {"id": "a", "v": 99}
    fake.bad_record = Record("bad", payload=["not", "an", "object"])
    work(alice)
    assert records(alice, "items")["a"].payload == {"id": "a", "v": 1}
    assert "bad" not in records(alice, "items")
    run = runs(alice, kind="sync")[-1]
    assert (run.status, run.error) == ("failed", "record payload is not an object")


def test_failed_full_list_does_not_count_missing(fake, alice):
    only(fake, "items")
    connect(alice)
    work()
    del fake.items["e"]
    fake.bad_record = Record("", {})  # page fails -> listing incomplete
    work(alice)
    assert records(alice, "items")["e"].missing_in_full_syncs == 0


def test_account_change_stops_immediately(fake, alice):
    only(fake, "items")
    connect(alice)
    work()
    fake.account = "acc-other"
    fake.items["z"] = {"id": "z"}
    work(alice)
    with subject_context(alice.subject_id):
        conn = SourceConnection.objects.get()
    assert conn.status == "needs_attention"
    assert "different account" in conn.status_detail
    assert "z" not in records(alice, "items")

    fake.requests.clear()
    work(alice)
    assert fake.requests == []  # no further fetches until the user acts


def test_account_id_in_page_is_checked(fake, alice, monkeypatch):
    only(fake, "items")
    connect(alice)
    work()
    original = fake.fetch
    monkeypatch.setattr(fake, "fetch", lambda c, r: Page(original(c, r).records, account_id="acc-other"))
    work(alice)
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.get().status == "needs_attention"


def test_transient_errors_back_off(fake, alice):
    only(fake, "items")
    connect(alice)
    work()
    fake.error = TransientError("the source did not answer in time")
    work(alice)
    first = state(alice, "items")
    assert (first.failures, first.last_error) == (1, "the source did not answer in time")
    assert timedelta(minutes=4) < first.next_run_at - timezone.now() <= timedelta(minutes=5)
    work(alice)
    assert timedelta(minutes=9) < state(alice, "items").next_run_at - timezone.now() <= timedelta(minutes=10)

    fake.error = None
    work(alice)
    assert (state(alice, "items").failures, state(alice, "items").last_error) == (0, "")


def test_rate_limit_waits_without_counting_as_failure(fake, alice):
    only(fake, "items")
    connect(alice)
    work()
    fake.error = RateLimited(retry_after=600)
    work(alice)
    s = state(alice, "items")
    assert s.failures == 0
    assert s.next_run_at - timezone.now() > timedelta(minutes=9)


def test_unexpected_errors_are_recorded_without_details(fake, alice, caplog):
    only(fake, "items")
    connect(alice)
    work()
    fake.error = RuntimeError("payload with synthetic-private-detail")
    with caplog.at_level(logging.DEBUG):
        work(alice)
    assert state(alice, "items").last_error == "internal error (RuntimeError)"
    assert "synthetic-private-detail" not in caplog.text


def test_credentials_never_appear_in_logs_or_runs(fake, alice, caplog):
    connect(alice)
    with caplog.at_level(logging.DEBUG):
        work()
        work(alice)
    assert KEY not in caplog.text
    assert all(KEY not in r.error for r in runs(alice))


def test_job_is_not_run_twice_while_claimed(fake, alice):
    only(fake, "items")
    connect(alice)
    work()
    with db_role("kindly_worker"), subject_context(alice.subject_id):
        s = SyncState.objects.get()
        SyncState.objects.update(next_run_at=timezone.now() - timedelta(seconds=1))
        assert sync.run_sync(s.pk, alice.subject_id) is True
        SyncState.objects.update(next_run_at=timezone.now() + sync.LEASE)  # as if still running
        assert sync.run_sync(s.pk, alice.subject_id) is False


# --- Interface, registry, rate limiter ----------------------------------------------


def test_new_source_works_without_changing_sync_logic(alice):
    """Acceptance criterion 5: a minimal new adapter, nothing else."""

    class TinySource(Adapter):
        source, label, version = "tiny", "Tiny", "1"
        data_types = {"notes": DataType("notes", "Notes", Capabilities(full_list=True))}

        def verify(self, credentials):
            return AccountInfo("tiny-account")

        def fetch(self, credentials, request):
            return Page([Record("n1", {"text": "synthetic"})])

    registry.register(TinySource())
    try:
        connect(alice, source="tiny")
        work()
        assert set(records(alice, "notes")) == {"n1"}
    finally:
        registry.unregister("tiny")


def test_choose_strategy_order():
    assert sync.choose_strategy(Capabilities(full_list=True, time_window=timedelta(days=1))) == "time_window"
    assert sync.choose_strategy(Capabilities(modified_since=True, full_list=True)) == "modified_since"
    assert sync.choose_strategy(Capabilities(manual_import=True)) is None


def test_rate_limiter_waits_for_free_slot():
    clock, slept = [0.0], []

    def sleep(seconds):
        slept.append(seconds)
        clock[0] += seconds

    limiter = RateLimiter(2, 10, clock=lambda: clock[0], sleep=sleep)
    limiter.acquire()
    limiter.acquire()
    limiter.acquire()
    assert slept == [10]


def test_backoff_grows_and_is_capped():
    assert sync.backoff(1) == timedelta(minutes=5)
    assert sync.backoff(3) == timedelta(minutes=20)
    assert sync.backoff(50) == timedelta(hours=6)


# --- Demo source and worker command -------------------------------------------------


def test_demo_source_end_to_end(alice):
    connect(alice, key="demo-synthetic", depth=60, source="demo")
    work()
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.get().status == "active"
        assert SyncState.objects.count() == 2
    assert 59 <= len(records(alice, "steps")) <= 62
    assert len(records(alice, "workouts")) > 100
    step = next(iter(records(alice, "steps").values()))
    assert step.occurred_tz == "Europe/Berlin"
    assert step.occurred_at.tzinfo is not None


def test_worker_command_runs_once(fake, alice, monkeypatch):
    # Inside the test transaction a real close would drop the connection.
    monkeypatch.setattr("core.management.commands.run_worker.close_old_connections", lambda: None)
    only(fake, "items")
    connect(alice)
    with db_role("kindly_worker"):
        call_command("run_worker", "--once")
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.get().status == "active"
        assert RawRecord.objects.count() == 5


def test_naive_timestamps_are_rejected():
    page = Page([Record("x", {}, occurred_at=datetime(2026, 1, 1))])
    with pytest.raises(Exception, match="time zone"):
        sync.validate(page)
    sync.validate(Page([Record("x", {}, occurred_at=datetime(2026, 1, 1, tzinfo=UTC))]))


@pytest.mark.django_db
def test_switched_off_data_type_is_not_fetched_until_switched_on(fake, alice):
    """ADR-0030: nothing is fetched while off; on again, it continues."""
    connect(alice)
    work()
    with subject_context(alice.subject_id):
        conn = SourceConnection.objects.get()
        conn.switched_off = ["items"]
        conn.save(update_fields=["switched_off"])
        before = ImportRun.objects.filter(data_type="items").count()
    work(alice)
    with subject_context(alice.subject_id):
        assert ImportRun.objects.filter(data_type="items").count() == before
        assert SyncState.objects.get(data_type="items").next_run_at > timezone.now()
        conn.switched_off = []
        conn.save(update_fields=["switched_off"])
    work(alice)
    with subject_context(alice.subject_id):
        assert ImportRun.objects.filter(data_type="items").count() == before + 1


# --- Robustness (test of 2026-12-07, AP 5) ----------------------------------------------------------


@pytest.mark.parametrize(
    "value,low,high",
    [
        ("1e12", 6 * 3600, 6 * 3600),
        ("nan", 60, 60),
        ("inf", 60, 60),
        ("Wed, 21 Oct 2015 07:28:00 GMT", 60, 60),
        ("120", 120, 120),
        (None, 60, 60),
        ("-5", 60, 60),
    ],
)
def test_retry_after_is_always_finite_and_between_a_minute_and_six_hours(value, low, high):
    """IMP-01, IMP-05: "1e12" or a date stopped the worker's pass."""
    from sources.adapters import parse_retry_after

    assert low <= parse_retry_after(value) <= high


def test_an_absurd_retry_after_does_not_break_the_pass(fake, alice):
    connect(alice)
    work(alice)
    fake.error = RateLimited(retry_after=1e12)
    work(alice)
    wait = state(alice, "items").next_run_at - timezone.now()
    assert timedelta(minutes=1) <= wait <= timedelta(hours=6, minutes=1)


def test_a_nul_character_is_removed_and_the_page_kept(fake, alice):
    """IMP-02: PostgreSQL's jsonb takes no NUL; before, the data type was blocked for good."""
    only(fake, "items")
    fake.items = {"a": {"id": "a", "note": "Synthetic\x00note"}, "b": {"id": "b", "v": 2}}
    connect(alice)
    work(alice)
    work(alice)
    found = records(alice, "items")
    assert set(found) == {"a", "b"} and found["a"].payload["note"] == "Syntheticnote"


def test_a_source_that_repeats_its_page_is_stopped(fake, alice, monkeypatch):
    """IMP-06: the same cursor again would be asked 10,000 times."""
    only(fake, "feed")
    fake.feed = [Record(f"k{i}", {"v": i}) for i in range(4)]
    monkeypatch.setattr(
        fake, "fetch", lambda credentials, request: Page([Record("x", {"v": 1})], cursor=5, has_more=True)
    )
    connect(alice)
    work(alice)
    work(alice)
    assert runs(alice, kind="sync")[-1].status == "failed"
    assert len(runs(alice, kind="sync")) <= 2


def test_runs_left_running_by_a_dead_worker_are_closed(fake, alice):
    """IMP-08."""
    conn = connect(alice)
    work(alice)
    with db_role("kindly_worker"), subject_context(alice.subject_id):
        ImportRun.objects.create(
            subject_id=alice.subject_id,
            connection_id=conn.pk,
            source="fake",
            kind="sync",
            adapter_version="7",
            started_at=timezone.now() - timedelta(hours=4),
        )
    work(alice)
    assert runs(alice, status="running") == []
    assert runs(alice, error="the run was interrupted")
