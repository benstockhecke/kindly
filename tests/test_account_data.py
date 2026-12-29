"""Data export and self-service account deletion (acceptance criteria 3 and 8). Synthetic data."""

import json

import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.urls import reverse

from conftest import PASSWORD, db_role, login
from core.rls import subject_context
from sources.models import ImportRun, RawRecord, SourceConnection, SourceCredential, SyncState
from test_sources_ui import KEY, connect_demo, reauthenticate
from test_sync import work

pytestmark = pytest.mark.django_db

SOURCE_TABLES = [SourceConnection, SourceCredential, SyncState, ImportRun, RawRecord]


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def signed_in(client, alice):
    login(client, "alice@example.com")
    reauthenticate(client)
    return client


def test_export_and_delete_require_fresh_login(client, alice):
    login(client, "alice@example.com")
    for name in ["export_data", "delete_account"]:
        response = client.get(reverse(name))
        assert response.url.startswith(reverse("account_reauthenticate")), name


def test_export_contains_own_data_but_no_secrets(signed_in, alice, make_user, totp_for, client):
    _, totp_secret = totp_for(alice)
    connect_demo(signed_in)
    work()
    # Another user with data of their own.
    bob = make_user("bob@example.com")
    other = client.__class__()
    login(other, "bob@example.com")
    reauthenticate(other)
    connect_demo(other, key="demo-bob-synthetic")
    work()

    # alice has TOTP now: a fresh login needs the code; reuse the session instead.
    from conftest import exported

    data, response = exported(signed_in, alice)
    assert response["Content-Disposition"].startswith("attachment;") and ".zip" in response["Content-Disposition"]
    assert response["Cache-Control"] == "no-store"
    body = json.dumps(data, ensure_ascii=False)

    assert data["format"] == "kindly-export/2"
    # every app adds its sections (ADR-0098); the file keeps its order (the account part first, ADR-0113)
    assert list(data) == [
        "format",
        "exported_at",
        "account",
        "security_log",
        "sessions",
        "administration_notes",
        "requests_under_the_gdpr",
        "beta_reports",
        "profile_settings",
        "connections",
        "devices",
        "sync_state",
        "import_runs",
        "diary_notes",
        "diary_settings",
        "documents",
        "calendar",
        "calendar_load_rules",
        "medications",
        "appointment_and_emergency",
        "womens_health_settings",
        "goals_and_experiments",
        "assistant",
        "raw_records",
        "raw_files",
        "shares",
        "shared_with_me",
        "focus_requests",
        "values",
        "episodes",
        "linking_choices",
        "linking_decisions",
        "analyses",
        "analysis_boards",
        "home_layout",
        "source_order",
        "month_values",
        "chart_axes",
        "named_periods",
        "watched_trends",
        "uploads",
        "contacts",
        "reminders",
        "care_plan",
        "share_notes",
        "share_views",
        "messages",
    ]
    assert data["account"]["email"] == "alice@example.com"
    assert data["account"]["mfa"][0]["type"] == "totp"
    assert [c["source"] for c in data["connections"]] == ["demo"]
    assert len(data["raw_records"]) > 100
    assert {"steps", "workouts"} <= {r["data_type"] for r in data["raw_records"]}
    assert data["import_runs"]

    # Never secrets, never someone else's data.
    for forbidden in [KEY, "demo-bob-synthetic", totp_secret, PASSWORD, "ciphertext", "bob@example.com"]:
        assert forbidden not in body, forbidden
    with subject_context(bob.subject_id):
        bob_account = SourceConnection.objects.get().external_account_id
    assert bob_account not in body


def test_delete_requires_matching_email_and_confirmation(signed_in, alice):
    response = signed_in.post(reverse("delete_account"), {"email": "someone@example.com", "confirm": "on"})
    assert response.status_code == 200
    response = signed_in.post(reverse("delete_account"), {"email": "alice@example.com"})
    assert response.status_code == 200
    assert get_user_model().objects.filter(pk=alice.pk).exists()


def test_delete_removes_account_data_and_all_sessions(signed_in, alice, client):
    connect_demo(signed_in)
    work()
    second_device = client.__class__()
    login(second_device, "alice@example.com")
    assert second_device.get(reverse("home")).status_code == 200

    response = signed_in.post(reverse("delete_account"), {"email": "Alice@Example.com", "confirm": "on"})
    assert response.status_code == 302 and response.url == reverse("account_login")

    assert not get_user_model().objects.filter(pk=alice.pk).exists()
    assert not EmailAddress.objects.filter(email="alice@example.com").exists()
    with subject_context(alice.subject_id), db_role("kindly_worker"):
        for model in SOURCE_TABLES:
            assert not model.objects.exists(), model.__name__
    # Signed out everywhere.
    assert signed_in.get(reverse("home")).status_code == 302
    assert second_device.get(reverse("home")).status_code == 302


def test_administrators_cannot_delete_themselves(client, make_user, totp_for):
    admin = make_user("root@example.com", staff=True)
    admin.is_superuser = True
    admin.save()
    code, _ = totp_for(admin)
    login(client, "root@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    reauthenticate(client)
    response = client.post(reverse("delete_account"), {"email": "root@example.com", "confirm": "on"})
    assert response.status_code == 302
    # Refused: admin accounts do not even reach the user area (ADR-0012).
    assert response.url == reverse("administration:index")
    assert get_user_model().objects.filter(pk=admin.pk).exists()


# --- Every table about a person is in the export (test of 2026-12-07, DB-01) -----------------------------------

# model -> the export section that holds it
EXPORTED = {
    "accounts.User": "account",
    "account.EmailAddress": "account",
    "accounts.AccountEmail": "account",
    "mfa.Authenticator": "account",
    "accounts.SecondFactor": "account",
    "accounts.ProfilePicture": "account",
    "accounts.PracticeMember": "account",
    "accounts.SecurityEvent": "security_log",
    "usersessions.UserSession": "sessions",
    "accounts.AccountSession": "sessions",
    "sources.SourceConnection": "connections",
    "sources.SourceDevice": "devices",
    "sources.SyncState": "sync_state",
    "sources.ImportRun": "import_runs",
    "sources.RawRecord": "raw_records",
    "sources.RawFile": "raw_files",
    "sources.FileUpload": "uploads",
    "sharing.Share": "shares",
    "sharing.ShareNote": "share_notes",
    "health.Episode": "episodes",
    "health.Observation": "values",
    "health.EpisodeLink": "linking_decisions",
    "health.LinkingChoice": "linking_choices",
    "health.SourcePriority": "source_order",
    "health.MonthView": "month_values",
    "health.ChartAxes": "chart_axes",
    "analysis.AnalysisRun": "analyses",
    "analysis.Board": "analysis_boards",
    "analysis.TrendList": "watched_trends",
    "analysis.NamedPeriod": "named_periods",
    "home.HomeLayout": "home_layout",
    "mind.MindSettings": "diary_settings",
    "contacts.Contact": "contacts",
    "documents.Document": "documents",
    "planner.PlanEntry": "calendar",
    "planner.LoadRules": "calendar_load_rules",
    "reminders.Reminder": "reminders",
    "reminders.ReminderMark": "reminders",
    "meds.Medication": "medications",
    "meds.MedicationEvent": "medications",
    "meds.MedicationPhoto": "medications",
    "careplan.Task": "care_plan",
    "visit.VisitNote": "appointment_and_emergency",
    "visit.EmergencyCard": "appointment_and_emergency",
    "women.WomenSettings": "womens_health_settings",
    "goals.Goal": "goals_and_experiments",
    "goals.Experiment": "goals_and_experiments",
    "feedback.Feedback": "beta_reports",
    "sharing.Message": "messages",
    "assistant.AssistantSettings": "assistant",
    "assistant.Message": "assistant",
    "assistant.Memory": "assistant",
    "assistant.AdvisorLog": "assistant",
    "core.ProfileSettings": "profile_settings",
    "accounts.AccountNote": "administration_notes",
    "accounts.DataRequest": "requests_under_the_gdpr",
}
# model -> why it is not in the export
NOT_EXPORTED = {
    "notices.Dismissal": "which announcement of the administration the person closed, only so it is not shown again (ADR-0146)",
    "core.GroupMembership": "the administration's groups, for its work only; the person never sees them (Ben, ADR-0145)",
    "admin.LogEntry": "Django's own admin log, only for administration accounts",
    "auth.Permission": "rights of administration accounts, no data about a person",
    "auth.Group": "roles of administration accounts, no data about a person",
    "accounts.InviteLinkUse": "which invitation link created the account; the link belongs to who invited",
    "core.Job": "the worker's queue: which item is next, no content (ADR-0099)",
    "planner.Involvement": "whether an appointment of a shared calendar concerns the person: only the calendar's "
    "id of the appointment and yes or no, derived from the calendar (ADR-0191)",
    "sources.SourceCredential": "access data to the sources: secrets are never exported (ADR-0006)",
    "sources.Blob": "the encrypted storage of files; their content is in documents and uploads",
    "sources.BlobChunk": "parts of Blob",
    "sources.SourceAction": "a pending action for a source (e.g. a task to create), done within minutes",
    "analysis.FeatureValue": "derived from the values in the export, recomputed every night",
    "analysis.AnalysisSchedule": "when the next analysis runs",
    "meds.MedicationLookup": "a pending web lookup of an ingredient; the result is in medications",
    "nutrition.Pending": "names waiting for an estimate; the meals are in raw_records",
    "core.ExportFile": "the export itself, deleted after seven days (ADR-0113)",
    "core.ExportChunk": "parts of ExportFile",
    "offline.OfflineDevice": "the devices set up for offline use: shown and removable on that page, no health data (ADR-0163)",
    "offline.OnceKey": "ids of entries already taken, only so that none is saved twice; deleted after 30 days (ADR-0163)",
    "oauth2_provider.Application": "an outside advisor's registration (ADR-0191): a name and Claude's return address",
    "oauth2_provider.Grant": "a sign-in code valid for two minutes (ADR-0191)",
    "oauth2_provider.AccessToken": "an outside advisor's key, stored hashed; listed and revocable in the settings",
    "oauth2_provider.RefreshToken": "an outside advisor's key, stored hashed; listed and revocable in the settings",
    "oauth2_provider.IDToken": "OpenID Connect is off (ADR-0191): never written",
    "oauth2_provider.DeviceGrant": "the device flow is not offered (ADR-0191): never written",
    "accounts.RoleExpiry": "until when an administration account has a role (ADR-0151), no data about a person",
}


def test_every_model_about_a_person_is_exported_or_has_a_reason():
    from django.apps import apps

    from core.contributions import export, export_account

    sections = {
        "account",
        "security_log",
        "sessions",
        "administration_notes",
        "requests_under_the_gdpr",
        *export.keys(),
        *export_account.keys(),
    }
    unknown = []
    for model in apps.get_models():
        names = {f.name for f in model._meta.get_fields()}
        if not names & {"subject", "subject_id", "user", "grantee"}:
            continue
        label = model._meta.label
        if label in NOT_EXPORTED:
            continue
        if EXPORTED.get(label) not in sections:
            unknown.append(label)
    assert not unknown, f"add to the export (core.contributions.export) or give a reason: {unknown}"


def _boxes(value):
    """Every encrypted box left anywhere in the export."""
    if isinstance(value, dict):
        found = [value] if {"ct", "kid", "nonce"} <= set(value) else []
        return found + [b for v in value.values() for b in _boxes(v)]
    if isinstance(value, list):
        return [b for v in value for b in _boxes(v)]
    return []


def test_the_export_holds_plain_text_and_marks_what_cannot_be_read(alice, monkeypatch):
    """DB-01, DB-03, DB-04: contacts, reminders, plan, share notes and planned activities in plain text; a box
    that cannot be opened is marked, not an empty text."""
    from datetime import date

    from accounts.data import export_user_data
    from contacts.models import Contact
    from core import notes
    from mind import activities
    from reminders.models import Reminder

    with db_role("kindly_web"), subject_context(alice.subject_id):
        activities.plan(alice.subject_id, "OPSACT Spaziergang", date.today())
        Contact.objects.create(subject_id=alice.subject_id, name="OPSCONTACT Partner", phone="0000")
        r = Reminder.objects.create(subject_id=alice.subject_id, kind="own", times=["08:00"])
        r.box = notes.encrypt({"title": "OPSREMIND Wasser"}, subject_id=alice.subject_id, ref=f"rem-{r.uid}")
        r.save()
        data = json.loads(json.dumps(export_user_data(alice), default=str))
    text = json.dumps(data, ensure_ascii=False)
    assert "OPSACT Spaziergang" in text and "OPSCONTACT" in text and "OPSREMIND Wasser" in text
    assert _boxes(data) == []
    # a key that is gone: marked
    monkeypatch.setattr(notes, "decrypt", lambda *a, **k: (_ for _ in ()).throw(notes.NoteKeyError("gone")))
    with db_role("kindly_web"), subject_context(alice.subject_id):
        data = json.loads(json.dumps(export_user_data(alice), default=str))
    assert data["reminders"][0]["unreadable"] is True
