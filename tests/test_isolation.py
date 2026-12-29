"""
Data isolation between users and between processes (ADR-0006, ADR-0008).

Acceptance criteria 1 (users see nothing of each other, no rows without
context), 4 (web cannot read stored credentials) and 8 (account deletion
removes everything). All data is synthetic.
"""

import pytest
from django.contrib.auth import get_user_model
from django.db import DatabaseError, connections, transaction
from django.utils import timezone

from conftest import db_role
from core.models import Subject
from core.rls import current_subject_id, subject_context
from sources.models import ImportRun, RawRecord, SourceConnection, SourceCredential, SyncState

pytestmark = pytest.mark.django_db

SOURCE_TABLES = [SourceConnection, SourceCredential, SyncState, ImportRun, RawRecord]


def fails(fn, using="data") -> bool:
    """True if the database refuses the operation (savepoint keeps the test usable)."""
    try:
        with transaction.atomic(using=using):
            fn()
    except DatabaseError:
        return True
    return False


def populate(user) -> SourceConnection:
    """One row in every source table, created as the worker would."""
    now = timezone.now()
    with subject_context(user.subject_id):
        conn = SourceConnection.objects.create(subject_id=user.subject_id, source="mock", external_account_id="acc-1")
        SourceCredential.objects.create(subject_id=user.subject_id, connection=conn, key_id="k1", ciphertext=b"x")
        with db_role("kindly_worker"):
            SyncState.objects.create(
                subject_id=user.subject_id, connection=conn, data_type="workouts", strategy="full_list", next_run_at=now
            )
            ImportRun.objects.create(
                subject_id=user.subject_id,
                connection=conn,
                source="mock",
                kind="sync",
                adapter_version="1",
                started_at=now,
            )
            RawRecord.objects.create(
                subject_id=user.subject_id,
                source="mock",
                external_account_id="acc-1",
                data_type="workouts",
                source_key="w1",
                payload={"synthetic": True},
                payload_sha256="0" * 64,
                first_seen_at=now,
                last_seen_at=now,
            )
    return conn


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def bob(make_user):
    return make_user("bob@example.com")


def test_no_rows_without_user_context(alice):
    populate(alice)
    assert current_subject_id() is None
    for model in SOURCE_TABLES:
        assert not model.objects.exists(), model.__name__


def test_users_only_see_their_own_rows(alice, bob):
    populate(alice)
    populate(bob)
    for user in (alice, bob):
        with subject_context(user.subject_id):
            for model in SOURCE_TABLES:
                users = set(model.objects.values_list("subject_id", flat=True))
                assert users == {user.subject_id}, model.__name__


def test_user_cannot_change_or_delete_other_users_rows(alice, bob):
    conn = populate(alice)
    with subject_context(bob.subject_id):
        assert SourceConnection.objects.filter(pk=conn.pk).update(status="active") == 0
        assert SourceConnection.objects.filter(pk=conn.pk).delete()[0] == 0
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.get(pk=conn.pk).status == "pending"


def test_user_cannot_create_rows_for_another_user(alice, bob):
    with subject_context(bob.subject_id):
        assert fails(lambda: SourceConnection.objects.create(subject_id=alice.subject_id, source="mock"))


def test_row_cannot_point_at_another_users_connection(alice, bob):
    conn = populate(alice)
    with subject_context(bob.subject_id), db_role("kindly_worker"):
        assert fails(
            lambda: SyncState.objects.create(
                subject_id=bob.subject_id,
                connection_id=conn.pk,
                data_type="x",
                strategy="full_list",
                next_run_at=timezone.now(),
            )
        )


def test_web_role_cannot_read_credential_ciphertext(alice):
    populate(alice)
    with subject_context(alice.subject_id):
        assert SourceCredential.objects.values_list("key_id", flat=True).get() == "k1"
        assert fails(lambda: list(SourceCredential.objects.values_list("ciphertext")))
        assert fails(lambda: SourceCredential.objects.get())


def test_worker_role_can_read_credentials_in_user_context(alice):
    populate(alice)
    with subject_context(alice.subject_id), db_role("kindly_worker"):
        assert bytes(SourceCredential.objects.get().ciphertext) == b"x"


def test_worker_role_has_no_access_to_accounts(alice):
    with db_role("kindly_worker"):
        assert fails(lambda: get_user_model().objects.count(), using="default")
        assert fails(lambda: list(get_user_model().objects.values_list("password")), using="default")


def test_worker_sees_schedule_but_no_data_without_context(alice, bob):
    populate(alice)
    populate(bob)
    with db_role("kindly_worker"):
        assert set(SyncState.objects.values_list("subject_id", flat=True)) == {alice.subject_id, bob.subject_id}
        assert not RawRecord.objects.exists()
        assert not SourceCredential.objects.exists()
        # The schedule may be read across users, but not changed.
        assert SyncState.objects.update(failures=5) == 0


def test_worker_sees_pending_connections_only(alice):
    conn = populate(alice)
    with db_role("kindly_worker"):
        assert list(SourceConnection.objects.values_list("pk", flat=True)) == [conn.pk]
    with subject_context(alice.subject_id):
        SourceConnection.objects.filter(pk=conn.pk).update(status="active")
    with db_role("kindly_worker"):
        assert not SourceConnection.objects.exists()


def test_web_role_cannot_write_raw_data(alice):
    populate(alice)
    with subject_context(alice.subject_id):
        assert fails(lambda: RawRecord.objects.update(payload={"tampered": True}))


def test_account_deletion_removes_all_source_data(alice, bob, make_user):
    populate(alice)
    populate(bob)
    admin = make_user("root@example.com", staff=True)
    # Deleted by someone who cannot see alice's data (e.g. on the admin
    # pages): the pseudonym goes first, the database cascades.
    with subject_context(admin.subject_id):
        get_user_model().objects.get(pk=alice.pk).delete()
    with subject_context(alice.subject_id):
        assert not Subject.objects.exists()
        for model in SOURCE_TABLES:
            assert not model.objects.exists(), model.__name__
    with subject_context(bob.subject_id):
        for model in SOURCE_TABLES:
            assert model.objects.count() == 1, model.__name__


def test_request_context_is_cleared_after_request(client, alice):
    client.force_login(alice)
    client.get("/")
    assert current_subject_id() is None


def test_subject_context_restores_previous_value(alice, bob):
    with subject_context(alice.subject_id):
        with subject_context(bob.subject_id):
            assert current_subject_id() == bob.subject_id
        assert current_subject_id() == alice.subject_id
    assert current_subject_id() is None


def test_tests_run_as_web_role():
    for alias in ["default", "data"]:
        with connections[alias].cursor() as cursor:
            cursor.execute("SELECT current_user")
            assert cursor.fetchone()[0] == "kindly_web", alias


@pytest.mark.parametrize("alias, table", [("data", "sync_state"), ("default", "accounts_user")])
def test_migrate_applies_grants_via_post_migrate_signal(alias, table):
    """The real stack relies on the signal (the test setup also grants directly)."""
    from django.core.management.sql import emit_post_migrate_signal

    def can_select():
        with connections[alias].cursor() as cursor:
            cursor.execute("SELECT has_table_privilege('kindly_web', %s, 'SELECT')", [table])
            return cursor.fetchone()[0]

    with db_role("kindly_owner"):
        with connections[alias].cursor() as cursor:
            cursor.execute(f"REVOKE ALL ON {table} FROM kindly_web")
        assert not can_select()
        emit_post_migrate_signal(verbosity=0, interactive=False, db=alias)
        assert can_select()
