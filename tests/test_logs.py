"""The audit log and the operations log (ADR-0148). Synthetic data."""

import pytest
from django.db import connections
from django.urls import reverse

from conftest import db_role
from test_blocks import admin

pytestmark = pytest.mark.django_db(databases=["default", "data"])


# --- Audit log ------------------------------------------------------------------------------------------------


def test_every_change_of_the_administration_is_in_the_audit_log(make_user, totp_for):
    from accounts.models import AuditEvent

    root = admin(make_user, totp_for)
    alice = make_user("alice@example.com")
    root.post(reverse("administration:user_action", args=[alice.pk, "lock"]))
    root.get(reverse("administration:user", args=[alice.pk]))
    entries = list(AuditEvent.objects.order_by("id").values_list("actor", "action", "target"))
    assert ("root@example.com", "changed", f"user:{alice.pk}") in entries
    assert ("root@example.com", "viewed", f"user:{alice.pk}") in entries
    assert AuditEvent.objects.filter(ip__isnull=False).exists()  # the address of the request, shortened
    page = root.get(reverse("administration:audit_log") + "?verify=1").content.decode()
    assert "Die Kette ist intakt" in page


def test_the_chain_shows_a_changed_entry(make_user):
    from accounts.audit_log import verify, write
    from accounts.models import AuditEvent

    for n in range(3):
        write("changed", f"user:{n}", "synthetic", actor_name="manage.py")
    assert verify() == {"entries": 3, "broken": None}
    middle = AuditEvent.objects.order_by("id")[1]
    with db_role("kindly_owner"):  # as only the database's owner could
        AuditEvent.objects.filter(pk=middle.pk).update(detail="forged")
    assert verify()["broken"] == middle.pk


def test_the_web_process_cannot_change_or_delete_entries(make_user):
    from django.db import ProgrammingError, transaction

    from accounts.audit_log import write

    write("changed", "user:1", "synthetic", actor_name="manage.py")
    with db_role("kindly_web"):
        for sql in ("UPDATE audit_event SET detail = 'x'", "DELETE FROM audit_event"):
            with pytest.raises(ProgrammingError), transaction.atomic(using="default"):
                connections["default"].cursor().execute(sql)


def test_housekeeping_removes_old_entries(settings):
    from datetime import timedelta

    from django.utils import timezone

    from accounts.audit_log import write
    from accounts.management.commands.housekeeping import run_once
    from accounts.models import AuditEvent
    from core import oplog
    from core.models import OpsEvent

    write("changed", "user:1", "old", actor_name="manage.py")
    oplog.record("job", "synthetic")
    with db_role("kindly_owner"):  # housekeeping runs as the owner
        AuditEvent.objects.update(at=timezone.now() - timedelta(days=settings.KINDLY_AUDIT_LOG_DAYS + 1))
        OpsEvent.objects.update(at=timezone.now() - timedelta(days=settings.KINDLY_OPS_LOG_DAYS + 1))
    oplog.record("job", "synthetic")
    with db_role("kindly_owner"):
        result = run_once()
    assert result["audit_log"] == 1 and result["operations_log"] == 1 and OpsEvent.objects.count() == 1


# --- Operations log -------------------------------------------------------------------------------------------


def test_jobs_and_errors_land_in_the_operations_log(make_user, client):
    from core import jobs, oplog
    from core.models import Job, OpsEvent

    jobs.register(jobs.Kind("synthetic.boom", jobs.SOON, lambda: [], lambda ref, subject_id: 1 / 0))
    jobs.register(jobs.Kind("synthetic.fine", jobs.SOON, lambda: [], lambda ref, subject_id: True))
    from django.utils import timezone

    with db_role("kindly_worker"):  # the worker's queue
        for kind in ("synthetic.boom", "synthetic.fine"):
            job = Job.objects.create(kind=kind, ref="1", due_at=timezone.now(), status=Job.RUNNING, attempts=1)
            jobs.run(job)
    found = {(e.name, e.status, e.code) for e in OpsEvent.objects.filter(kind="job")}
    assert ("synthetic.boom", oplog.FAILED, "ZeroDivisionError") in found and ("synthetic.fine", oplog.OK, "") in found


def test_a_synchronisation_is_logged_without_the_person(make_user, client):
    from conftest import login
    from core.models import OpsEvent
    from test_sources_ui import connect_demo, reauthenticate
    from test_sync import work

    make_user("alice@example.com")
    login(client, "alice@example.com")
    reauthenticate(client)
    connect_demo(client)
    work()
    lines = list(OpsEvent.objects.filter(kind__in=["verify", "sync"]).values("kind", "name", "status", "count"))
    assert any(line["kind"] == "verify" and line["name"] == "demo" for line in lines)
    assert any(line["kind"] == "sync" and line["name"].startswith("demo/") and line["status"] == "ok" for line in lines)
    columns = {f.name for f in OpsEvent._meta.get_fields()}
    assert not columns & {"subject", "subject_id", "user", "email", "ip"}  # no person, ever


def test_mail_is_logged(settings):
    from unittest import mock

    from django.core.mail import EmailMessage

    from core.mail import LoggingBackend
    from core.models import OpsEvent

    backend = LoggingBackend.__new__(LoggingBackend)  # the SMTP part is replaced below
    with mock.patch("django.core.mail.backends.smtp.EmailBackend.send_messages", return_value=1):
        backend.send_messages([EmailMessage("Synthetic", "x", to=["a@example.com"])])
    with mock.patch("django.core.mail.backends.smtp.EmailBackend.send_messages", side_effect=OSError("down")):
        with pytest.raises(OSError):
            backend.send_messages([EmailMessage("Synthetic", "x", to=["a@example.com"])])
    assert sorted(OpsEvent.objects.filter(kind="mail").values_list("status", "code")) == [
        ("failed", "OSError"),
        ("ok", ""),
    ]


def test_the_pages(make_user, totp_for):
    from core import oplog

    oplog.record("sync", "demo/steps", oplog.FAILED, duration_ms=120, code="TransientError")
    oplog.record("sync", "demo/steps", oplog.OK, duration_ms=80, count=10)
    root = admin(make_user, totp_for)
    page = root.get(reverse("administration:operations_log")).content.decode()
    assert "demo/steps" in page and "TransientError" in page and "50.0 %" in page.replace(",", ".")
    assert root.get(reverse("administration:logs")).status_code == 200
    viewer = admin(make_user, totp_for, "support@example.com", superuser=False, roles=["Support"])
    assert viewer.get(reverse("administration:operations_log")).status_code == 403
    assert viewer.get(reverse("administration:audit_log")).status_code == 403
