"""
Work that grows with all data, out of the request and the deploy (data
architecture review 2026-12-08, AP 2, ADR-0113): the export as a worker job,
the recomputation as a job per person, reminders in the person's own time
zone and at most once. Synthetic accounts only.
"""

import secrets
from datetime import UTC, datetime, timedelta

import pytest
from django.core import mail
from django.db import connections
from django.urls import reverse
from django.utils import timezone

from conftest import db_role, exported
from core.models import ExportChunk, ExportFile, Job
from core.rls import ensure_subject, subject_context
from sources.models import RawRecord
from sources.sync import payload_hash
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    user = make_user("alice@example.com")
    ensure_subject(user.subject_id)
    return user


def _records(user, n, size=0, data_type="daily", source="resmed"):
    now = timezone.now()
    rows = []
    for i in range(n):
        day = (datetime(2023, 1, 1) + timedelta(days=i)).date().isoformat()
        payload = {
            "therapy_day": day,
            "values": {"Duration": 400.0, "AHI": 1.0},
            "padding": secrets.token_hex(size // 2),
        }  # does not compress: like real curves
        rows.append(
            RawRecord(
                subject_id=user.subject_id,
                source=source,
                external_account_id="acc",
                data_type=data_type,
                source_key=f"k{i}",
                payload=payload,
                payload_sha256=payload_hash(payload),
                occurred_at=datetime(2023, 1, 1, tzinfo=UTC) + timedelta(days=i),
                first_seen_at=now,
                last_seen_at=now,
            )
        )
    with db_role("kindly_worker"), subject_context(user.subject_id):
        RawRecord.objects.bulk_create(rows, batch_size=500)


# --- Export (DA-01) ------------------------------------------------------------------------------


def _reauthenticated(user):
    from test_sources_ui import reauthenticate

    client = signed_in(user.email)
    reauthenticate(client)
    return client


def test_the_export_is_prepared_by_the_worker_then_downloaded(alice):
    _records(alice, 3)
    client = _reauthenticated(alice)
    client.post(reverse("export_data"))
    page = client.get(reverse("export_data")).content.decode()
    assert "wird erstellt" in page or "being prepared" in page
    client.post(reverse("export_data"))  # asking again while it is prepared: still one
    with subject_context(alice.subject_id):
        assert ExportFile.objects.count() == 1
    data, download = exported(client, alice)
    assert download["Content-Type"] == "application/zip"
    assert len(data["raw_records"]) == 3 and data["account"]["email"] == "alice@example.com"
    assert data["format"] == "kindly-export/2"
    with subject_context(alice.subject_id):
        found = ExportFile.objects.get()
        assert found.status == "done" and found.expires_at > timezone.now() + timedelta(days=6)
        # stored encrypted: the payload is in no chunk in plain text (nor compressed recognisably)
        assert not any(b"therapy_day" in bytes(c) for c in ExportChunk.objects.values_list("ciphertext", flat=True))
    assert (
        "Download" in client.get(reverse("export_data")).content.decode()
        or "herunterladen" in client.get(reverse("export_data")).content.decode().lower()
    )


def test_nobody_else_downloads_an_export(alice, make_user):
    client = _reauthenticated(alice)
    _, _ = exported(client, alice)
    with subject_context(alice.subject_id):
        uid = ExportFile.objects.get().uid
    bob = make_user("bob@example.com")
    ensure_subject(bob.subject_id)
    assert _reauthenticated(bob).get(reverse("export_download", args=[uid])).status_code == 404


def test_the_notice_comes_once_without_content_and_old_exports_go(alice):
    from accounts.exporting import build, due, notify_ready

    client = _reauthenticated(alice)
    exported(client, alice)
    mail.outbox.clear()
    with db_role("kindly_owner"):
        assert notify_ready() == 1
        assert notify_ready() == 0
    assert len(mail.outbox) == 1 and "/settings/export/" in mail.outbox[0].body
    assert "therapy" not in mail.outbox[0].body
    with db_role("kindly_worker"), subject_context(alice.subject_id):
        export = ExportFile.objects.get()
        ExportFile.objects.filter(pk=export.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
    with db_role("kindly_worker"):
        assert (str(export.pk), alice.subject_id) in due()
        assert build(export.pk, alice.subject_id)
    with subject_context(alice.subject_id):
        assert not ExportFile.objects.exists() and not ExportChunk.objects.exists()


def test_a_large_export_stays_small_in_memory(alice):
    """DA-01: about 24 MB of raw data. Before, the whole export was held in memory several times over;
    now the worker holds one page of rows and one chunk."""
    import tracemalloc

    from accounts.data import account_part
    from accounts.exporting import build, read_archive, request_export

    _records(alice, 1200, size=20_000)
    with subject_context(alice.subject_id):
        found = request_export(alice, account_part(alice))
    tracemalloc.start()
    with db_role("kindly_worker"):
        assert build(found.pk, alice.subject_id)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert peak < 60 * 1024 * 1024, peak  # the raw data alone are 24 MB, as JSON text more
    with subject_context(alice.subject_id):
        found.refresh_from_db()
        assert found.chunks > 1
        from accounts.exporting import plain_chunks

        assert len(read_archive(b"".join(plain_chunks(found)))["raw_records"]) == 1200


# --- Recomputation (DA-04) -----------------------------------------------------------------------


def test_remap_queues_a_job_per_person_and_the_worker_does_it(alice, make_user):
    from django.core.management import call_command

    from core import jobs
    from health.models import Observation

    bob = make_user("bob@example.com")
    ensure_subject(bob.subject_id)
    _records(alice, 3)
    with db_role("kindly_owner"):
        call_command("remap")  # what migrate does on every deploy: queue, never wait
    with db_role("kindly_worker"):
        assert set(Job.objects.filter(kind="health.remap").values_list("subject_id", flat=True)) >= {
            alice.subject_id,
            bob.subject_id,
        }
        with subject_context(alice.subject_id):
            assert not Observation.objects.exists()  # nothing done yet
        while jobs.work(limit=10):
            pass
        assert not Job.objects.filter(kind="health.remap").exists()
        with subject_context(alice.subject_id):
            assert Observation.objects.filter(source="resmed").exists()


def test_the_search_for_pending_records_pages_by_key(alice):
    """ZUG-02: 2,000 records, 10 pages; each search starts after the last record, so together they
    read each record once instead of everything again per page."""
    from health.mapping import BATCH, map_pending

    _records(alice, 2000)
    searches = []

    def watch(execute, sql, params, many, context):
        if 'FROM "raw_record"' in sql and "LIMIT 200" in sql and "FOR UPDATE" not in sql:
            searches.append(sql)
        return execute(sql, params, many, context)

    with db_role("kindly_worker"), subject_context(alice.subject_id), connections["data"].execute_wrapper(watch):
        done, _ = map_pending(RawRecord.objects.all())
    assert done == 2000
    assert len(searches) == 2000 // BATCH + 1
    assert all('"raw_record"."id" > ' in s for s in searches)


def test_the_migrate_service_no_longer_waits_for_the_recomputation():
    """It only queues the jobs (manage.py remap without --now)."""
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    path = root / "compose.yaml" if (root / "compose.yaml").exists() else root / "release" / "compose.yaml"
    compose = path.read_text()
    migrate = [line for line in compose.splitlines() if "manage.py migrate --noinput --database data" in line]
    assert migrate and all("remap --now" not in line and "remap --all" not in line for line in migrate)


# --- Reminders (DA-19, KON-08 b) -----------------------------------------------------------------


def _reminder(user, time="08:00"):
    client = signed_in(user.email)
    client.post(
        reverse("reminders:index"),
        {"action": "add", "kind": "own", "title": "Synthetic pill", "time": [time], "email": "on"},
    )


def _at(zone: str, hour: int, minute: int = 5):
    """Tomorrow at this local time in ``zone``."""
    from zoneinfo import ZoneInfo

    day = timezone.localdate() + timedelta(days=1)
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=ZoneInfo(zone))


def test_reminders_follow_the_persons_time_zone(alice):
    from core.profile import set_zone
    from reminders.mail import send_due

    _reminder(alice)
    with subject_context(alice.subject_id):
        set_zone(alice.subject_id, "America/New_York")
    mail.outbox.clear()
    # 08:05 in Berlin is 02:05 in New York: nothing yet
    with db_role("kindly_owner"):
        assert send_due(_at("Europe/Berlin", 8)) == 0
        # 08:05 in New York: now
        assert send_due(_at("America/New_York", 8)) == 1
    assert len(mail.outbox) == 1


def test_a_reminder_email_goes_out_at_most_once(alice, monkeypatch):
    from reminders import mail as reminder_mail

    _reminder(alice)
    mail.outbox.clear()

    def broken(*args, **kwargs):
        raise RuntimeError("the mail server is gone")

    monkeypatch.setattr("django.core.mail.send_mail", broken)
    moment = _at("Europe/Berlin", 8)
    with db_role("kindly_owner"):
        with pytest.raises(RuntimeError):
            reminder_mail.send_due(moment)
        monkeypatch.undo()
        assert reminder_mail.send_due(moment) == 0  # marked before sending: not again every five minutes
    assert mail.outbox == []


def test_the_time_zone_is_a_setting_and_today_follows_it(alice):
    from core.profile import zone_name

    client = signed_in("alice@example.com")
    page = client.get(reverse("personal_settings")).content.decode()
    assert "America/New York" in page
    client.post(
        reverse("personal_settings"),
        {"first_name": "", "language": "de", "time_zone": "Asia/Tokyo", "address": "du", "view_mode": "full"},
    )
    with subject_context(alice.subject_id):
        assert zone_name(alice.subject_id) == "Asia/Tokyo"
