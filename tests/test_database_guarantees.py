"""
Guarantees the database gives, not only the Python code (data architecture
review 2026-12-08, AP 3, ADR-0114). Read from the catalogue of the test
database, so a forgotten line in a new migration fails here. Synthetic data.
"""

from datetime import date

import pytest
from django.db import IntegrityError, connections, transaction

from core.rls import ensure_subject, subject_context

pytestmark = pytest.mark.django_db

# table -> why it has no Row-Level Security
WITHOUT_RLS = {
    "worker_job": "only the worker reads it (ADR-0099): kind, pseudonym and the id of an item, no health data",
}

PERSONAL = """
    SELECT c.oid, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
     WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
       AND EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid AND NOT a.attisdropped
                    AND a.attname IN ('subject_id', 'share_id'))"""


def _rows(sql, params=None):
    with connections["data"].cursor() as cursor:
        cursor.execute(sql, params or [])
        return cursor.fetchall()


def unprotected() -> list[str]:
    """Personal tables without ENABLE, FORCE and a policy (DA-07)."""
    found = _rows(f"""
        SELECT p.relname, c.relrowsecurity, c.relforcerowsecurity,
               (SELECT count(*) FROM pg_policy x WHERE x.polrelid = p.oid)
          FROM ({PERSONAL}) p JOIN pg_class c ON c.oid = p.oid""")
    return sorted(
        name
        for name, enabled, forced, policies in found
        if not (enabled and forced and policies) and name not in WITHOUT_RLS
    )


def unbound_keys() -> list[str]:
    """Foreign keys between two tables with subject_id that do not hold subject_id, and are not
    accompanied by one that does for the same column (DA-05)."""
    keys = _rows(f"""
        WITH personal AS ({PERSONAL.replace("'subject_id', 'share_id'", "'subject_id'")})
        SELECT con.conrelid::regclass::text, con.confrelid::regclass::text,
               array(SELECT a.attname::text FROM unnest(con.conkey) k
                     JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = k)
          FROM pg_constraint con
          JOIN personal child ON child.oid = con.conrelid JOIN personal parent ON parent.oid = con.confrelid
         WHERE con.contype = 'f' AND con.convalidated""")
    bound = {
        (child, parent, tuple(sorted(c for c in cols if c != "subject_id")))
        for child, parent, cols in keys
        if "subject_id" in cols
    }
    return sorted(
        f"{child}.{cols[0]} -> {parent}"
        for child, parent, cols in keys
        if "subject_id" not in cols and (child, parent, tuple(sorted(cols))) not in bound
    )


def test_every_personal_table_has_row_level_security():
    assert unprotected() == []


def test_the_check_notices_a_table_without_row_level_security():
    """A migration that switches RLS off (here inside a savepoint) fails the check."""
    with transaction.atomic(using="data"):
        with connections["data"].cursor() as cursor:
            cursor.execute("SET LOCAL ROLE kindly_owner")
            cursor.execute("ALTER TABLE goal DISABLE ROW LEVEL SECURITY")
        assert unprotected() == ["goal"]
        transaction.set_rollback(True, using="data")


def test_every_key_between_personal_tables_names_the_person_too():
    assert unbound_keys() == []


SAME_PERSON = [
    ("observation", "raw_record_id", "raw_record"),
    ("episode", "raw_record_id", "raw_record"),
    ("observation", "episode_id", "episode"),
    ("episode_link", "first_id", "raw_record"),
    ("episode_link", "second_id", "raw_record"),
    ("meds_event", "medication_id", "meds_medication"),
    ("meds_photo", "medication_id", "meds_medication"),
    ("meds_lookup", "medication_id", "meds_medication"),
    ("reminder_mark", "reminder_id", "reminder"),
    ("share_note", "share_id", "share"),
    ("documents_document", "contact_id", "contacts_contact"),
    ("source_action", "connection_id", "source_connection"),
    ("file_upload", "blob_id", "blob"),
    ("export_chunk", "export_id", "export_file"),
    ("blob", "upload_id", "file_upload"),  # the pieces of an upload (ADR-0160)
]


@pytest.mark.parametrize(("child", "column", "parent"), SAME_PERSON)
def test_a_row_can_only_point_at_a_row_of_the_same_person(child, column, parent):
    """The 13 keys of SCH-01 (and the export's chunks): a validated key (column, subject_id) -> (id, subject_id)."""
    found = _rows(
        """
        SELECT con.convalidated, pg_get_constraintdef(con.oid) FROM pg_constraint con
         WHERE con.contype = 'f' AND con.conrelid = %s::regclass AND con.confrelid = %s::regclass
           AND pg_get_constraintdef(con.oid) LIKE %s""",
        [child, parent, f"FOREIGN KEY ({column}, subject_id) REFERENCES {parent}(id, subject_id)%"],
    )
    assert found and found[0][0], found


@pytest.fixture
def two(make_user):
    users = [make_user("alice@example.com"), make_user("bob@example.com")]
    for user in users:
        ensure_subject(user.subject_id)
    return users


def test_an_intake_cannot_point_at_someone_elses_medication(two):
    from django.utils import timezone

    from meds import service
    from meds.models import MedicationEvent

    alice, bob = two
    with subject_context(alice.subject_id):
        med = service.save(
            alice.subject_id,
            None,
            {
                "name": "Synthomed",
                "strength": "",
                "dose": "",
                "reason": "",
                "note": "",
                "form": "tablet",
                "times": [],
                "as_needed": True,
                "remind": False,
            },
        )
    with subject_context(bob.subject_id):
        with pytest.raises(IntegrityError), transaction.atomic(using="data"):
            MedicationEvent.objects.create(
                subject_id=bob.subject_id, medication_id=med.pk, kind="taken", day=date(2026, 12, 1), at=timezone.now()
            )


# --- Business rules (DA-06) ---------------------------------------------------------------------

CHECKS = [
    "named_period_order",
    "analysis_run_period",
    "analysis_run_status",
    "analysis_run_requester",
    "concept_plausible",
    "episode_order",
    "observation_order",
    "episode_link_order",
    "episode_link_decision",
    "meds_medication_order",
    "meds_event_kind",
    "meds_event_strength",
    "meds_lookup_status",
    "reminder_order",
    "reminder_mark_state",
    "careplan_task_order",
    "careplan_task_status",
    "careplan_task_origin",
    "planner_entry_status",
    "planner_entry_origin",
    "share_kind",
    "share_link_ends",
    "assistant_message_role",
    "assistant_message_status",
    "source_action_status",
    "schedule_setting_ranges",
    "experiment_days",
    "worker_job_status",
    "export_file_status",
]


@pytest.mark.parametrize("name", CHECKS)
def test_every_rule_is_a_validated_check_in_the_database(name):
    assert _rows("SELECT convalidated FROM pg_constraint WHERE contype = 'c' AND conname = %s", [name]) == [(True,)]


def _refused(fn):
    with pytest.raises(IntegrityError), transaction.atomic(using="data"):
        fn()


def test_the_database_refuses_what_the_rules_forbid(two):
    from django.utils import timezone

    from analysis.models import AnalysisRun, NamedPeriod
    from core.models import Job
    from meds import service
    from meds.models import MedicationEvent
    from sharing.models import Share

    alice, _bob = two
    with subject_context(alice.subject_id):
        _refused(
            lambda: NamedPeriod.objects.create(
                subject_id=alice.subject_id, name="x", start=date(2026, 12, 2), end=date(2026, 12, 1)
            )
        )
        _refused(
            lambda: AnalysisRun.objects.create(
                subject_id=alice.subject_id, recipe="discover", recipe_version=1, status="Done"
            )
        )
        med = service.save(
            alice.subject_id,
            None,
            {
                "name": "Synthomed",
                "strength": "",
                "dose": "",
                "reason": "",
                "note": "",
                "form": "tablet",
                "times": [],
                "as_needed": True,
                "remind": False,
            },
        )
        _refused(
            lambda: MedicationEvent.objects.create(
                subject_id=alice.subject_id,
                medication=med,
                kind="effect",
                day=date(2026, 12, 1),
                at=timezone.now(),
                strength=7,
            )
        )
        _refused(
            lambda: MedicationEvent.objects.create(
                subject_id=alice.subject_id, medication=med, kind="took", day=date(2026, 12, 1), at=timezone.now()
            )
        )
        _refused(
            lambda: Share.objects.create(
                subject_id=alice.subject_id,
                kind="link",
                label="x",
                role="friend",
                domains=["sleep"],
                consent_version="1",
            )
        )
    from conftest import db_role

    with db_role("kindly_worker"):
        _refused(lambda: Job.objects.create(kind="x", ref="1", status="done", due_at=timezone.now()))


# --- After an account is deleted (DA-20, DB-07) ---------------------------------------------------


def test_a_share_stays_as_a_record_when_the_recipient_deletes_their_account(two):
    from django.utils import timezone

    from accounts.data import delete_account
    from sharing.models import Share

    alice, bob = two
    with subject_context(alice.subject_id):
        share = Share.objects.create(
            subject_id=alice.subject_id,
            grantee_id=bob.subject_id,
            label="Coach",
            role="trainer",
            domains=["training"],
            consent_version="1",
            grantee_hmac="b" * 64,
        )
    delete_account(bob)
    with subject_context(alice.subject_id):
        kept = Share.objects.get(pk=share.pk)
    assert kept.grantee_id is None and kept.revoked_at is not None and kept.revoked_at <= timezone.now()
    assert kept.grantee_hmac == ""  # nobody can claim it with the same address later


def test_open_suggestions_of_a_deleted_professional_end(two):
    from accounts.data import delete_account
    from careplan.models import Task
    from planner.models import PlanEntry

    alice, pro = two
    with subject_context(alice.subject_id):
        task = Task.objects.create(
            subject_id=alice.subject_id,
            kind="measure",
            box={},
            start=date(2026, 12, 1),
            status="suggested",
            origin="professional",
            suggested_by=pro.subject_id,
        )
        entry = PlanEntry.objects.create(
            subject_id=alice.subject_id,
            kind="activity",
            box={},
            day=date(2026, 12, 9),
            status="suggested",
            origin="professional",
            suggested_by=pro.subject_id,
        )
    delete_account(pro)
    with subject_context(alice.subject_id):
        task.refresh_from_db()
        entry.refresh_from_db()
    assert (task.suggested_by, task.status) == (None, "declined")
    assert (entry.suggested_by, entry.status) == (None, "declined")


def test_deleting_a_thing_leaves_no_reference_behind(two):
    """Generic references: the reminder of a medication or task, a contact on the emergency card."""
    from contacts.models import Contact
    from meds import service
    from reminders.models import Reminder
    from visit.models import EmergencyCard

    alice, _bob = two
    with subject_context(alice.subject_id):
        med = service.save(
            alice.subject_id,
            None,
            {
                "name": "Synthomed",
                "strength": "",
                "dose": "",
                "reason": "",
                "note": "",
                "form": "tablet",
                "times": ["08:00"],
                "as_needed": False,
                "remind": True,
            },
        )
        assert Reminder.objects.filter(kind="medication", ref=str(med.uid)).exists()
        service.delete(med)
        assert not Reminder.objects.filter(kind="medication", ref=str(med.uid)).exists()
        contact = Contact.objects.create(subject_id=alice.subject_id, name="Synthetic Helper", phone="0000")
        EmergencyCard.objects.create(subject_id=alice.subject_id, box={}, contacts=[contact.pk])
        contact.delete()
        assert EmergencyCard.objects.get().contacts == []


def test_the_models_and_the_migrations_agree():
    """Hand-written migrations (NOT VALID checks, concurrent indexes) keep Django's model state exact."""
    import io

    from django.core.management import call_command

    from conftest import db_role

    out = io.StringIO()
    with db_role("kindly_owner"):  # it reads the list of applied migrations
        call_command("makemigrations", "--check", "--dry-run", stdout=out)
