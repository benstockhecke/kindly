"""
Additions to the administration (ADR-0151): state of the system, data sources with the emergency brake, mail
templates and test mail, requests under the GDPR and data breaches, notes on accounts, roles for a time.
All accounts and data are synthetic.
"""

from datetime import date, timedelta

import pytest
from django.contrib.auth.models import Group
from django.core import mail
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import AccountNote, BackupRun, Breach, DataRequest, Deadline, Release, RoleExpiry, SecurityEvent
from conftest import db_role, login, source_page
from test_roles import signed_in_admin
from test_sync import connect, fake  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


@pytest.fixture
def owner(make_user, totp_for):
    return signed_in_admin(make_user, totp_for, "owner@example.com", superuser=True)


def role_name(key):
    from accounts.roles import predefined_names

    return predefined_names()[key]


# --- Dates ----------------------------------------------------------------------------------------------------------


def test_one_month_ends_on_the_last_day_of_a_short_month():
    from accounts.privacy import add_months

    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)
    assert add_months(date(2026, 11, 15), 3) == date(2027, 2, 15)
    assert add_months(date(2026, 12, 10), 1) == date(2027, 1, 10)


# --- System ---------------------------------------------------------------------------------------------------------


def test_the_release_is_noted_once_per_version(settings):
    from accounts.system import note_release, release

    settings.KINDLY_VERSION = "v9.9.9-test"
    note_release()
    note_release()
    assert Release.objects.filter(version="v9.9.9-test").count() == 1
    assert release()["since"] is not None


def test_backups_noted_by_the_script_and_warned_about_when_too_old(settings, owner):
    from accounts.system import backups

    settings.KINDLY_BACKUP_MAX_HOURS = 0
    assert backups()["expected"] is False and not backups()["stale"]
    settings.KINDLY_BACKUP_MAX_HOURS = 26
    assert backups()["stale"]  # none at all
    call_command("record_backup", "ok", "--bytes", "2048", "--release", "v1")
    assert not backups()["stale"] and backups()["last_ok"].size_bytes == 2048
    BackupRun.objects.update(at=timezone.now() - timedelta(hours=30))
    assert backups()["stale"]
    page = owner.get(reverse("administration:index")).content.decode()
    assert "Keine Sicherung seit mehr als 26 Stunden." in page
    call_command("record_backup", "ok")
    call_command("record_backup", "failed")
    assert backups()["failed_since"] == 1
    assert "Die letzte Sicherung ist fehlgeschlagen." in owner.get(reverse("administration:index")).content.decode()
    # no copy off the host set up: no warning for it (docs/betrieb.md: none for now)
    assert not backups()["offsite_stale"]


def test_the_certificate_end_date_is_read_and_warned_about(settings, monkeypatch, owner):
    from django.core.cache import cache

    from accounts import system

    settings.KINDLY_TLS_CHECK = "caddy:443"
    cache.delete("kindly:certificate")
    soon = timezone.now() + timedelta(days=5)
    monkeypatch.setattr(system, "_fetch_certificate", lambda address, name: (soon - timedelta(days=90), soon))
    found = system.certificate()
    assert found["warn"] and found["days"] in (4, 5)
    assert "Das Zertifikat der Seite läuft in" in owner.get(reverse("administration:index")).content.decode()
    cache.delete("kindly:certificate")
    # Caddy's own CA on the test systems: 12 hours, renewed after 8; 5 hours left is fine
    start = timezone.now() - timedelta(hours=7)
    monkeypatch.setattr(system, "_fetch_certificate", lambda address, name: (start, start + timedelta(hours=12)))
    assert system.certificate()["warn"] is False
    cache.delete("kindly:certificate")
    monkeypatch.setattr(
        system,
        "_fetch_certificate",
        lambda address, name: (start - timedelta(hours=4), start + timedelta(hours=8, minutes=-30)),
    )
    assert system.certificate()["warn"] is True  # half an hour of 11.5 left: Caddy did not renew
    cache.delete("kindly:certificate")

    def refuse(address, name):
        raise ConnectionRefusedError

    monkeypatch.setattr(system, "_fetch_certificate", refuse)
    assert system.certificate() == {"error": "ConnectionRefusedError", "warn": False}
    cache.delete("kindly:certificate")
    settings.KINDLY_TLS_CHECK = ""
    assert system.certificate() is None


def test_the_system_page_for_every_administration_account_deadlines_only_with_the_right(make_user, totp_for, owner):
    plain = signed_in_admin(make_user, totp_for, "plain@example.com")
    page = plain.get(reverse("administration:system"))
    assert page.status_code == 200 and "Datenbank" in page.content.decode()
    assert "Neue Frist" not in page.content.decode()
    assert (
        plain.post(
            reverse("administration:deadline_new"), {"name": "x", "due": "2027-01-01", "warn_days": 30}
        ).status_code
        == 403
    )
    due = timezone.localdate() + timedelta(days=10)
    answer = owner.post(
        reverse("administration:deadline_new"),
        {
            "name": "Microsoft-Client-Secret",
            "due": due.isoformat(),
            "warn_days": 30,
            "note": "Im Azure-Portal erneuern",
        },
    )
    assert answer.status_code == 302
    deadline = Deadline.objects.get()
    overview = owner.get(reverse("administration:index")).content.decode()
    assert "Microsoft-Client-Secret läuft in 10 Tagen ab." in overview
    # far away: no warning
    owner.post(
        reverse("administration:deadline_save", args=[deadline.pk]),
        {"name": "Microsoft-Client-Secret", "due": (due + timedelta(days=400)).isoformat(), "warn_days": 30},
    )
    assert "Microsoft-Client-Secret" not in owner.get(reverse("administration:index")).content.decode()
    owner.post(reverse("administration:deadline_save", args=[deadline.pk]), {"delete": "1"})
    assert not Deadline.objects.exists()


def test_consent_counts_only_persons(make_user):
    from accounts.system import consent

    make_user("p1@example.com")
    make_user("p2@example.com", consent=False)
    make_user("pro@example.com", kind="professional", consent=False)
    found = consent()
    assert found["current"] == 1 and found["never"] == 1 and found["total"] == 2


# --- Data sources ---------------------------------------------------------------------------------------------------


def test_connections_are_counted_per_source_each_week(make_user):
    from core.models import UsageCount
    from core.rls import ensure_subject, subject_context
    from core.usage import count_subject, summary, week_of
    from sources.models import SourceConnection

    for email, status in (("a@example.com", "active"), ("b@example.com", "needs_attention")):
        user = make_user(email)
        ensure_subject(user.subject_id)
        with subject_context(user.subject_id):
            SourceConnection.objects.create(
                subject_id=user.subject_id, source="garmin", external_account_id="x", status=status
            )
        count_subject(f"usage:{week_of().isoformat()}:{user.subject_id}", user.subject_id)
    sums = {(r.metric, r.key): r.count for r in UsageCount.objects.filter(week=week_of())}
    assert sums[("connection", "garmin")] == 2 and sums[("source_attention", "garmin")] == 1
    found = summary(weeks=2)
    assert found["connections"]["garmin"] == 2 and found["connections_attention"]["garmin"] == 1


def test_a_paused_source_is_asked_nothing_and_goes_on_when_resumed(make_user, totp_for, fake, owner):  # noqa: F811
    from core.rls import subject_context
    from sources.models import SyncState
    from test_sync import runs, work

    alice = make_user("alice@example.com")
    connect(alice)
    plain = signed_in_admin(make_user, totp_for, "plain@example.com", roles=[role_name("audit")])
    assert plain.get(reverse("administration:sources")).status_code == 200
    assert plain.post(reverse("administration:source_pause", args=["fake"])).status_code == 403

    from sources import registry

    label = str(registry.get("fake").label)  # the confirmation step asks for the name (ADR-0152, E5)
    step = owner.post(reverse("administration:source_pause", args=["fake"]), {"note": "Schnittstelle geändert"})
    assert step.status_code == 200 and label in step.content.decode()  # nothing paused yet
    assert (
        owner.post(
            reverse("administration:source_pause", args=["fake"]),
            {"note": "Schnittstelle geändert", "confirm_word": label},
        ).status_code
        == 302
    )
    page = owner.get(reverse("administration:sources")).content.decode()
    assert "angehalten" in page and "Schnittstelle geändert" in page
    # a new connection is not even checked
    work(alice)
    assert fake.requests == [] and runs(alice) == []
    assert SourceConnectionStatus(alice) == "pending"

    # the person sees why
    person = Client()
    login(person, "alice@example.com")
    detail = source_page(person, "fake")
    assert "vorübergehend für alle angehalten" in detail

    owner.post(reverse("administration:source_pause", args=["fake"]), {"resume": "1"})
    work(alice)
    assert SourceConnectionStatus(alice) == "active"
    # once verified the fetching runs; pausing again stops it: the job is only moved on
    owner.post(reverse("administration:source_pause", args=["fake"]), {"confirm_word": label})
    before = len(fake.requests)
    work(alice)
    assert len(fake.requests) == before
    with subject_context(alice.subject_id):
        assert all(s.next_run_at > timezone.now() for s in SyncState.objects.all())
    from django.contrib.admin.models import LogEntry

    assert LogEntry.objects.filter(change_message__startswith="source fake paused").exists()


def SourceConnectionStatus(user):  # noqa: N802
    from core.rls import subject_context
    from sources.models import SourceConnection

    with subject_context(user.subject_id):
        return SourceConnection.objects.get().status


def test_file_sources_cannot_be_paused(owner):
    from sources import registry
    from sources.adapters import FileSource

    file_source = next(a.source for a in registry.all_adapters() if isinstance(a, FileSource))
    assert owner.post(reverse("administration:source_pause", args=[file_source])).status_code == 404
    assert owner.post(reverse("administration:source_pause", args=["nothing"])).status_code == 404


# --- Mails ----------------------------------------------------------------------------------------------------------


def test_every_mail_renders_in_both_forms_of_address():
    from accounts.system_admin import _mails, render_mail

    for key in _mails():
        informal, formal = render_mail(key, False), render_mail(key, True)
        assert informal["subject"] and informal["body"] and formal["body"], key
        assert "{{" not in informal["body"] and "%(" not in informal["body"], key
    assert render_mail("password_reset", False)["body"] != render_mail("password_reset", True)["body"]


def test_the_test_mail_goes_only_to_ones_own_address(make_user, totp_for, owner):
    plain = signed_in_admin(make_user, totp_for, "plain@example.com")
    assert plain.get(reverse("administration:mails")).status_code == 403
    page = owner.get(reverse("administration:mails") + "?mail=invitation&form=sie")
    assert page.status_code == 200 and "Einladung" in page.content.decode()
    mail.outbox.clear()
    owner.post(reverse("administration:test_mail"), {"to": "someone@example.com"})
    assert [m.to for m in mail.outbox] == [["owner@example.com"]]


# --- Privacy --------------------------------------------------------------------------------------------------------


def test_requests_under_the_gdpr_with_their_deadline(make_user, totp_for, owner):
    person = make_user("asks@example.com")
    received = timezone.localdate() - timedelta(days=40)
    answer = owner.post(
        reverse("administration:data_request_new"),
        {
            "kind": "access",
            "received": received.isoformat(),
            "channel": "Brief",
            "account": "ASKS@example.com",
            "status": "open",
            "note": "Auskunft per Brief erbeten",
        },
    )
    assert answer.status_code == 302, answer.content.decode()[:2000]
    found = DataRequest.objects.get()
    assert found.user == person and found.due < timezone.localdate()
    overview = owner.get(reverse("administration:index")).content.decode()
    assert "Anfrage nach der DSGVO ist überfällig" in overview
    # done needs the day it was answered
    bad = owner.post(
        reverse("administration:data_request", args=[found.pk]),
        {"kind": "access", "received": received.isoformat(), "account": "asks@example.com", "status": "done"},
    )
    assert bad.status_code == 200 and DataRequest.objects.get().status == "open"
    owner.post(
        reverse("administration:data_request", args=[found.pk]),
        {
            "kind": "access",
            "received": received.isoformat(),
            "account": "asks@example.com",
            "status": "done",
            "done_on": timezone.localdate().isoformat(),
            "identity_checked": "on",
        },
    )
    assert DataRequest.objects.get().status == "done"
    assert "überfällig" not in owner.get(reverse("administration:index")).content.decode()
    # neither an account nor who asks: refused
    owner.post(
        reverse("administration:data_request_new"),
        {"kind": "other", "received": received.isoformat(), "status": "open"},
    )
    assert DataRequest.objects.count() == 1


def test_the_privacy_role_and_who_may_see_it(make_user, totp_for):
    privacy = signed_in_admin(make_user, totp_for, "privacy@example.com", roles=[role_name("privacy")])
    audit = signed_in_admin(make_user, totp_for, "audit@example.com", roles=[role_name("audit")])
    support = signed_in_admin(make_user, totp_for, "support@example.com", roles=[role_name("support")])
    assert privacy.get(reverse("administration:privacy")).status_code == 200
    assert support.get(reverse("administration:privacy")).status_code == 403
    assert audit.get(reverse("administration:privacy")).status_code == 200
    assert audit.get(reverse("administration:data_request_new")).status_code == 403
    item = DataRequest.objects.create(kind="erasure", received=timezone.localdate(), requester="Brief von A. B.")
    assert (
        audit.post(
            reverse("administration:data_request", args=[item.pk]),
            {"kind": "erasure", "received": item.received.isoformat(), "requester": "x", "status": "open"},
        ).status_code
        == 403
    )
    assert reverse("administration:privacy") in privacy.get(reverse("administration:index")).content.decode()  # menu
    assert reverse("administration:privacy") not in support.get(reverse("administration:index")).content.decode()


def test_data_breaches_and_the_72_hours(owner):
    noticed = timezone.localtime() - timedelta(hours=10)
    form = {
        "noticed_at": noticed.strftime("%Y-%m-%dT%H:%M"),
        "what": "Falsch versandte Mail (synthetisch)",
        "risk": "risk",
    }
    assert owner.post(reverse("administration:breach_new"), form).status_code == 302
    overview = owner.get(reverse("administration:index")).content.decode()
    assert "Eine Datenpanne ist noch nicht gemeldet" in overview
    breach = Breach.objects.get()
    # closing without a report is refused; "unlikely" needs the reasons
    assert owner.post(reverse("administration:breach", args=[breach.pk]), {**form, "closed": "on"}).status_code == 200
    assert (
        owner.post(reverse("administration:breach", args=[breach.pk]), {**form, "risk": "unlikely"}).status_code == 200
    )
    owner.post(
        reverse("administration:breach", args=[breach.pk]),
        {**form, "reported_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M"), "closed": "on"},
    )
    assert Breach.objects.get().closed
    assert "Datenpanne" not in owner.get(reverse("administration:index")).content.decode()


# --- Notes on an account --------------------------------------------------------------------------------------------


def test_notes_on_an_account_and_in_the_persons_export(make_user, totp_for):
    support = signed_in_admin(make_user, totp_for, "support@example.com", roles=[role_name("support")])
    audit = signed_in_admin(make_user, totp_for, "audit@example.com", roles=[role_name("audit")])
    person = make_user("noted@example.com")
    url = reverse("administration:account_note", args=[person.pk])
    assert audit.post(url, {"text": "x"}).status_code == 403
    assert support.post(url, {"text": "  Rückruf bekannte Nummer,\n Identität geprüft  "}).status_code == 302
    note = AccountNote.objects.get()
    assert note.text == "Rückruf bekannte Nummer, Identität geprüft" and note.author == "support@example.com"
    assert "Identität geprüft" in audit.get(reverse("administration:user", args=[person.pk])).content.decode()

    from accounts.data import account_part

    assert [n["text"] for n in account_part(person)["administration_notes"]] == [note.text]


# --- Roles for a time -----------------------------------------------------------------------------------------------


def test_a_role_until_a_day_ends_by_itself(make_user, owner):
    from accounts.system import expire_roles

    helper = make_user("helper@example.com", staff=True)
    support = Group.objects.get(kindly_role__key="support")
    url = reverse("administration:user_roles", args=[helper.pk])
    yesterday = timezone.localdate() - timedelta(days=1)
    owner.post(url, {"roles": [support.pk], f"until_{support.pk}": yesterday.isoformat()})
    assert not helper.groups.exists()  # a day in the past is refused
    last = timezone.localdate() + timedelta(days=3)
    owner.post(url, {"roles": [support.pk], f"until_{support.pk}": last.isoformat()})
    assert helper.groups.filter(pk=support.pk).exists()
    assert RoleExpiry.objects.get(user=helper).until == last
    page = owner.get(reverse("administration:user", args=[helper.pk])).content.decode()
    assert f'value="{last.isoformat()}"' in page and "Rollen auf Zeit: Support bis" in page

    assert expire_roles(timezone.now()) == 0
    with db_role("kindly_owner"):  # housekeeping runs as the owner role
        assert expire_roles(timezone.now() + timedelta(days=4)) == 1
    assert not helper.groups.exists() and not RoleExpiry.objects.exists()
    event = SecurityEvent.objects.filter(user=helper, kind="roles_changed").latest("at")
    assert "ended" in event.detail

    # the date goes when the role is given without one again
    owner.post(url, {"roles": [support.pk], f"until_{support.pk}": last.isoformat()})
    owner.post(url, {"roles": [support.pk]})
    assert not RoleExpiry.objects.exists() and helper.groups.filter(pk=support.pk).exists()


def test_new_rights_are_in_the_roles_that_need_them():
    from accounts.roles import PREDEFINED_ROLES, SENSITIVE

    assert "sources.pause_source" in PREDEFINED_ROLES["operation"][2]
    assert "accounts.add_accountnote" in PREDEFINED_ROLES["support"][2]
    assert {"accounts.view_breach", "accounts.change_breach"} <= set(PREDEFINED_ROLES["security"][2])
    assert "sources.pause_source" in SENSITIVE
    assert "accounts.change_datarequest" not in PREDEFINED_ROLES["audit"][2]


def test_nothing_of_a_person_in_the_system_tables():
    """No column of the system's tables points to a person (only data requests and notes do, by purpose)."""
    for model in (Release, BackupRun, Deadline, Breach):
        for field in model._meta.get_fields():
            assert not getattr(field, "related_model", None), (model, field.name)


def test_answered_requests_go_after_three_years():
    from accounts.management.commands.housekeeping import run_once

    old = timezone.localdate() - timedelta(days=3 * 366 + 2)
    DataRequest.objects.create(kind="access", received=old, requester="x", status="done", done_on=old)
    DataRequest.objects.create(kind="access", received=old, requester="y", status="open")
    BackupRun.objects.create(ok=True, at=timezone.now() - timedelta(days=400))
    with db_role("kindly_owner"):
        found = run_once()
    assert found["data_requests"] == 1 and found["backup_runs"] == 1
    assert list(DataRequest.objects.values_list("requester", flat=True)) == ["y"]  # open ones stay
