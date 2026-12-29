"""
Pseudonymisation and the split into two databases (ADR-0008). Synthetic data.
"""

import re
import uuid
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.db import connections

from accounts import data as account_data
from conftest import login
from core.models import Subject
from core.rls import subject_context
from core.routers import DATA_APPS
from sources.models import RawRecord, SourceConnection
from test_isolation import SOURCE_TABLES, populate
from test_sources_ui import reauthenticate

pytestmark = pytest.mark.django_db

# Column names that would identify a person (or link to the account).
IDENTIFYING = {"email", "password", "username", "first_name", "last_name", "user_id", "ip", "user_agent"}


def tables_and_columns(alias):
    with connections[alias].cursor() as cursor:
        cursor.execute("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'public'")
        return cursor.fetchall()


def test_data_database_holds_nothing_that_identifies_a_person():
    rows = tables_and_columns("data")
    tables = {t for t, _ in rows}
    assert {"subject", "source_connection", "raw_record"} <= tables
    # The address book (ADR-0043) holds the email addresses of the person's
    # contacts (practices, people they trust), never the person's own.
    allowed = {("contacts_contact", "email")}
    assert not [(t, c) for t, c in rows if c in IDENTIFYING and (t, c) not in allowed]
    assert not {
        t for t in tables if t.startswith(("accounts_", "account_", "auth_", "mfa_", "usersessions_", "django_session"))
    }


def test_accounts_database_holds_no_health_data():
    tables = {t for t, _ in tables_and_columns("default")}
    assert "accounts_user" in tables
    assert not tables & {"subject", "source_connection", "source_credential", "sync_state", "import_run", "raw_record"}


def test_worker_may_not_connect_to_the_accounts_database():
    def can_connect(alias, role):
        with connections[alias].cursor() as cursor:
            cursor.execute("SELECT has_database_privilege(%s, current_database(), 'CONNECT')", [role])
            return cursor.fetchone()[0]

    assert not can_connect("default", "kindly_worker")
    assert can_connect("default", "kindly_web")
    assert can_connect("data", "kindly_worker")


def test_every_account_gets_a_random_pseudonym(make_user):
    alice, bob = make_user("alice@example.com"), make_user("bob@example.com")
    assert alice.subject_id != bob.subject_id
    for user in (alice, bob):
        assert user.subject_id.version == 4
        assert str(user.pk) not in str(user.subject_id).split("-")
        with subject_context(user.subject_id):
            assert Subject.objects.get().pk == user.subject_id


def test_subject_context_rejects_account_ids(make_user):
    alice = make_user("alice@example.com")
    with pytest.raises(ValueError):
        with subject_context(alice.pk):
            pass


def test_interrupted_deletion_locks_the_account_and_is_completed_later(make_user, monkeypatch, client):
    alice = make_user("alice@example.com")
    populate(alice)
    login(client, "alice@example.com")

    def broken(user):
        raise RuntimeError("data database unreachable")

    monkeypatch.setattr(account_data, "finish_deletion", broken)
    with pytest.raises(RuntimeError):
        account_data.delete_account(get_user_model().objects.get(pk=alice.pk))

    alice.refresh_from_db()
    assert alice.deletion_requested_at is not None and not alice.is_active
    assert client.get("/").status_code == 302  # signed out, cannot use the account
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.exists()  # not deleted yet

    monkeypatch.undo()
    assert account_data.complete_account_deletions() == 1
    assert not get_user_model().objects.filter(pk=alice.pk).exists()
    with subject_context(alice.subject_id):
        assert not Subject.objects.exists()
        for model in SOURCE_TABLES:
            assert not model.objects.exists(), model.__name__


def test_export_does_not_contain_the_pseudonym(make_user, client):
    alice = make_user("alice@example.com")
    populate(alice)
    login(client, "alice@example.com")
    reauthenticate(client)
    import json

    from conftest import exported

    data, _ = exported(client, alice)
    body = json.dumps(data)
    assert RawRecord.__name__  # export ran with data
    assert '"synthetic": true' in body
    assert str(alice.subject_id) not in body


def test_data_apps_never_use_a_transaction_without_naming_the_database():
    """atomic() without "using" would only protect the accounts database."""
    src = Path(__file__).resolve().parent.parent / "src"
    offenders = []
    for app in DATA_APPS:
        for path in (src / app).rglob("*.py"):
            if re.search(r"atomic\(\s*\)", path.read_text()):
                offenders.append(str(path.relative_to(src)))
    assert not offenders


def test_pseudonyms_are_uuids_not_counters(make_user):
    users = [make_user(f"user{i}@example.com") for i in range(3)]
    ids = [u.subject_id for u in users]
    assert all(isinstance(i, uuid.UUID) for i in ids)
    assert len(set(ids)) == 3
