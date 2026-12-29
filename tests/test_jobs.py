"""
The worker's jobs (ADR-0099): kinds registered by the apps, the highest
priority first, retries, and several workers side by side without doing a
job twice. Synthetic kinds only.
"""

import threading
from datetime import timedelta

import pytest
from django.db import connections
from django.utils import timezone

from conftest import db_role
from core import jobs
from core.models import Job


@pytest.fixture
def kinds(monkeypatch):
    """Only the kinds of the test."""
    registered = {}
    monkeypatch.setattr(jobs, "KINDS", registered)
    return registered


def kind(key, priority, items, handle):
    """Like the apps' kinds: an item is due until it was handled (or failed), and the handler looks itself whether
    there is still something to do: an item found due may be done by another worker before it is planned."""
    due = list(items)

    def done(ref, subject_id):
        if ref in items and ref not in due:
            return False
        result = handle(ref, subject_id)
        if ref in due:
            due.remove(ref)
        return result

    return jobs.Kind(key, priority, lambda: [(ref, None) for ref in due], done)


@pytest.mark.django_db(databases=["default", "data"])
def test_the_highest_priority_comes_first_and_new_short_work_moves_ahead(kinds):
    order = []
    later_photos = []

    def fetch(ref, subject_id):
        order.append(f"sync {ref}")
        if ref == "1":
            later_photos.append("p")  # a person uploads a photo while the fetching runs
        return True

    def photo(ref, subject_id):
        order.append(f"photo {ref}")
        later_photos.remove(ref)
        return True

    jobs.register(kind("test.sync", jobs.BACKGROUND, ["1", "2"], fetch))
    jobs.register(jobs.Kind("test.photo", jobs.INTERACTIVE, lambda: [(p, None) for p in later_photos], photo))
    with db_role("kindly_worker"):
        assert jobs.work() == 3
        assert not Job.objects.exists()  # done jobs go
    assert order == ["sync 1", "photo p", "sync 2"]


@pytest.mark.django_db(databases=["default", "data"])
def test_an_item_is_planned_once(kinds):
    jobs.register(kind("test.once", jobs.SOON, ["7"], lambda ref, subject_id: True))
    with db_role("kindly_worker"):
        jobs.plan()
        jobs.plan()
        assert Job.objects.filter(kind="test.once").count() == 1


@pytest.mark.django_db(databases=["default", "data"])
def test_errors_are_retried_with_pauses_then_kept_a_day(kinds):
    calls = []

    def broken(ref, subject_id):
        calls.append(ref)
        raise ValueError("synthetic")

    jobs.register(kind("test.broken", jobs.SOON, ["x"], broken))
    with db_role("kindly_worker"):
        assert jobs.work() == 0
        job = Job.objects.get()
        assert (job.status, job.attempts, job.last_error) == ("queued", 1, "ValueError")
        assert job.due_at > timezone.now()  # a pause before the next try
        for _ in range(jobs.MAX_ATTEMPTS - 1):
            Job.objects.update(due_at=timezone.now())
            jobs.work()
        assert Job.objects.get().status == "failed" and len(calls) == jobs.MAX_ATTEMPTS
        jobs.work()  # not planned again while it is failed
        assert len(calls) == jobs.MAX_ATTEMPTS
        Job.objects.update(started_at=timezone.now() - timedelta(days=2))
        jobs.plan()  # a day later it may be tried again
        assert Job.objects.get().status == "queued"


@pytest.mark.django_db(databases=["default", "data"])
def test_later_keeps_the_job_for_another_try(kinds):
    def not_yet(ref, subject_id):
        raise jobs.Later

    jobs.register(kind("test.later", jobs.INTERACTIVE, ["c"], not_yet))
    with db_role("kindly_worker"):
        assert jobs.work() == 0
        job = Job.objects.get()
        assert job.status == "queued" and job.due_at > timezone.now() and job.attempts == 1


@pytest.mark.django_db(databases=["default", "data"])
def test_a_job_of_a_worker_that_died_is_free_again(kinds):
    jobs.register(kind("test.stuck", jobs.SOON, [], lambda ref, subject_id: True))
    with db_role("kindly_worker"):
        Job.objects.create(
            kind="test.stuck",
            ref="s",
            status="running",
            due_at=timezone.now(),
            started_at=timezone.now() - jobs.LEASE - timedelta(minutes=1),
        )
        assert jobs.work() == 1
        assert not Job.objects.exists()


@pytest.mark.django_db(transaction=True, databases=["default", "data"])
def test_two_workers_side_by_side_do_every_job_once(kinds):
    items = [str(i) for i in range(40)]
    seen, lock = [], threading.Lock()

    def slow(ref, subject_id):
        with lock:
            seen.append(ref)
        threading.Event().wait(0.01)
        return True

    jobs.register(kind("test.parallel", jobs.SOON, items, slow))
    jobs.plan()
    start = threading.Barrier(2)

    def worker():
        try:
            start.wait()
            while jobs.work(limit=5):
                pass
        finally:
            connections.close_all()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert sorted(seen, key=int) == items  # each once
    assert not Job.objects.exists()


@pytest.mark.django_db(databases=["default", "data"])
def test_a_job_that_runs_too_long_is_stopped_and_counted_as_an_error(kinds):
    """AP 5 / U-1: a small file must not keep the worker busy for hours."""
    import time

    def endless(ref, subject_id):
        time.sleep(5)
        return True

    jobs.register(jobs.Kind("test.slow", jobs.SOON, lambda: [("x", None)], endless, seconds=1))
    with db_role("kindly_worker"):
        started = time.monotonic()
        jobs.work(limit=1)
        assert time.monotonic() - started < 3
        assert Job.objects.get().last_error == "TimeLimit"


@pytest.mark.django_db(databases=["default", "data"])
def test_a_job_whose_worker_keeps_dying_fails_instead_of_coming_back(kinds):
    jobs.register(kind("test.crash", jobs.SOON, [], lambda ref, subject_id: True))
    with db_role("kindly_worker"):
        Job.objects.create(
            kind="test.crash",
            ref="c",
            status="running",
            due_at=timezone.now(),
            attempts=jobs.MAX_ATTEMPTS,
            started_at=timezone.now() - jobs.LEASE - timedelta(minutes=1),
        )
        jobs.plan()
        assert Job.objects.get().status == "failed" and Job.objects.get().last_error == "worker died"
