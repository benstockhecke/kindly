"""
Writing at the same time (data architecture review 2026-12-08, AP 1, ADR-0112).

Paths that replace data (delete and create, read-modify-write) must hold a
lock or have a unique key in the database: two requests at the same moment
(a double click, two devices, a remap during an entry) must not leave two
copies. Each test starts two threads with their own connection at the same
moment (pattern of test_jobs). Synthetic accounts only.
"""

import threading
from datetime import date, timedelta

import pytest
from django.db import connections
from django.utils import timezone

from core.rls import ensure_subject, subject_context
from sources.models import RawRecord
from sources.sync import payload_hash

pytestmark = pytest.mark.django_db(transaction=True, databases=["default", "data"])


def side_by_side(fn, times=2):
    """Run ``fn`` in ``times`` threads that start together; returns the errors."""
    start, errors = threading.Barrier(times), []

    def run():
        try:
            start.wait()
            fn()
        except Exception as exc:  # noqa: BLE001 - reported to the test
            errors.append(repr(exc))
        finally:
            connections.close_all()

    threads = [threading.Thread(target=run) for _ in range(times)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    return errors


@pytest.fixture
def person(make_user):
    user = make_user("race@example.com")
    ensure_subject(user.subject_id)
    return user


def test_translating_the_same_record_twice_at_once_writes_every_value_once(person):
    """DA-02: 99 of 100 records had duplicates before the lock."""
    from health.mapping import map_pending
    from health.models import Episode, Observation
    from test_health import GARMIN_SLEEP, T0

    sid = person.subject_id
    with subject_context(sid):
        pks = []
        for n in range(8):
            payload = {**GARMIN_SLEEP, "calendarDate": (date(2026, 11, 1) + timedelta(days=n)).isoformat()}
            pks.append(
                RawRecord.objects.create(
                    subject_id=sid,
                    source="garmin",
                    external_account_id="acc",
                    data_type="sleep",
                    source_key=f"s{n}",
                    payload=payload,
                    payload_sha256=payload_hash(payload),
                    occurred_at=T0,
                    first_seen_at=timezone.now(),
                    last_seen_at=timezone.now(),
                ).pk
            )
        map_pending(RawRecord.objects.all())
        once = {pk: Observation.objects.filter(raw_record_id=pk).count() for pk in pks}
        episodes = {pk: Episode.objects.filter(raw_record_id=pk).count() for pk in pks}
    assert all(once.values())
    for pk in pks:
        with subject_context(sid):
            RawRecord.objects.filter(pk=pk).update(mapped_sha256="stale")

        def translate(pk=pk):
            with subject_context(sid):
                map_pending(RawRecord.objects.filter(pk=pk))

        assert side_by_side(translate) == []
        with subject_context(sid):
            assert Observation.objects.filter(raw_record_id=pk).count() == once[pk]
            assert Episode.objects.filter(raw_record_id=pk).count() == episodes[pk]
    with subject_context(sid):  # schema.md D4: no duplicate of one translation
        from django.db.models import Count

        assert (
            not Observation.objects.values("raw_record_id", "ordinal").annotate(n=Count("id")).filter(n__gt=1).exists()
        )


def test_the_database_refuses_a_second_copy_of_a_translation(person):
    from django.db import IntegrityError, transaction

    from health.mapping import map_pending
    from health.models import Observation
    from test_health import GARMIN_SLEEP, T0

    sid = person.subject_id
    with subject_context(sid):
        RawRecord.objects.create(
            subject_id=sid,
            source="garmin",
            external_account_id="acc",
            data_type="sleep",
            source_key="s",
            payload=GARMIN_SLEEP,
            payload_sha256=payload_hash(GARMIN_SLEEP),
            occurred_at=T0,
            first_seen_at=timezone.now(),
            last_seen_at=timezone.now(),
        )
        map_pending(RawRecord.objects.all())
        row = Observation.objects.order_by("pk").first()
        row.pk = None
        with pytest.raises(IntegrityError), transaction.atomic(using="data"):
            row.save()


def test_a_double_click_on_taken_gives_one_answer(person):
    """DA-03: 42 of 50 days had two answers before."""
    from meds import service
    from meds.models import SKIPPED, TAKEN, MedicationEvent

    sid = person.subject_id
    with subject_context(sid):
        med = service.save(
            sid,
            None,
            {
                "name": "Synthomed",
                "strength": "5 mg",
                "dose": "1",
                "reason": "",
                "note": "",
                "form": "tablet",
                "times": ["08:00"],
                "as_needed": False,
                "remind": False,
            },
        )
    for n in range(6):
        day = date(2026, 11, 1) + timedelta(days=n)

        def taken(day=day):
            with subject_context(sid):
                service.record(med, TAKEN, day, "08:00")

        assert side_by_side(taken) == []
        with subject_context(sid):
            assert MedicationEvent.objects.filter(medication=med, day=day, slot="08:00").count() == 1
    with subject_context(sid):  # the latest answer replaces the earlier one
        service.record(med, SKIPPED, date(2026, 11, 1), "08:00")
        answers = MedicationEvent.objects.filter(medication=med, day=date(2026, 11, 1), slot="08:00")
        assert [a.kind for a in answers] == [SKIPPED]


def test_two_first_page_views_start_one_daily_analysis(person):
    from analysis import schedule
    from analysis.models import AnalysisRun

    sid = person.subject_id

    def first_view():
        with subject_context(sid):
            schedule.start(sid, "trends")

    assert side_by_side(first_view, times=3) == []
    with subject_context(sid):
        assert AnalysisRun.objects.filter(recipe="trends", requested_by="auto").count() == 1


def test_two_ticks_at_once_both_count(person):
    """DA-22: ticking two days at the same moment keeps both."""
    from careplan import service
    from careplan.models import Task

    sid = person.subject_id
    with subject_context(sid):
        task = Task.objects.create(subject_id=sid, kind="measure", box={}, start=date(2026, 11, 1))
    days = iter([date(2026, 11, 2), date(2026, 11, 3)])
    lock = threading.Lock()

    def tick():
        with lock:
            day = next(days)
        with subject_context(sid):
            service.tick(Task.objects.get(pk=task.pk), day)

    assert side_by_side(tick) == []
    with subject_context(sid):
        assert Task.objects.get(pk=task.pk).done_days == ["2026-11-02", "2026-11-03"]
