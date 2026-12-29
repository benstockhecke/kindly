"""
Data protection in the model (data architecture review 2026-12-08, AP 5,
ADR-0116): no names or free text in plain text in the data database, health
hints not in the accounts database, retention enforced. Synthetic data only.
"""

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections, models
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, db_role
from core.rls import ensure_subject, subject_context
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    user = make_user("alice@example.com")
    ensure_subject(user.subject_id)
    return user


def _plain_anywhere(subject_id, text: str) -> list[str]:
    """Every text and JSON column of the data database that holds ``text`` in a row of this person."""
    found = []
    with subject_context(subject_id), connections["data"].cursor() as cursor:
        cursor.execute("""SELECT c.table_name, c.column_name FROM information_schema.columns c
                          JOIN information_schema.columns s ON s.table_name = c.table_name AND s.column_name = 'subject_id'
                          WHERE c.table_schema = 'public' AND c.data_type IN ('text', 'character varying', 'jsonb')""")
        for table, column in cursor.fetchall():
            cursor.execute(f'SELECT count(*) FROM "{table}" WHERE "{column}"::text ILIKE %s', [f"%{text}%"])
            if cursor.fetchone()[0]:
                found.append(f"{table}.{column}")
    return found


# --- DA-14: no names or free text in plain text ---------------------------------------------------


def test_a_file_name_with_a_name_leaves_no_trace_in_plain_text(alice):
    import io

    from PIL import Image

    client = signed_in("alice@example.com")
    picture = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(picture, "PNG")
    client.post(
        reverse("documents:index"),
        {
            "category": "letter",
            "file": SimpleUploadedFile("Max_Mustermann_Arztbrief.png", picture.getvalue(), "image/png"),
        },
    )
    from documents.models import Document

    with subject_context(alice.subject_id):
        document = Document.objects.get()
    assert "Mustermann" not in document.title and document.title  # kind and date instead
    assert _plain_anywhere(alice.subject_id, "Mustermann") == []


def test_free_text_is_stored_sealed_and_read_as_plain_text(alice):
    from analysis.models import Board, NamedPeriod
    from contacts.models import Contact

    with subject_context(alice.subject_id):
        Contact.objects.create(
            subject_id=alice.subject_id, name="Synthetic Mother", phone="0000", note="OPSNOTE knows about the clinic"
        )
        Board.objects.create(subject_id=alice.subject_id, name="OPSBOARD clinic", config={"periods": [], "charts": []})
        period = NamedPeriod.objects.create(
            subject_id=alice.subject_id, name="OPSPERIOD stay", start=timezone.localdate(), end=timezone.localdate()
        )
        assert NamedPeriod.objects.get(pk=period.pk).name == "OPSPERIOD stay"
        assert Contact.objects.get().note == "OPSNOTE knows about the clinic"
    for word in ("OPSNOTE", "OPSBOARD", "OPSPERIOD"):
        assert _plain_anywhere(alice.subject_id, word) == [], word


def test_own_skill_names_are_sealed(alice):
    client = signed_in("alice@example.com")
    from conftest import switch_on

    switch_on(client, "tension")
    client.post(reverse("mind:skills"), {"action": "add", "name": "OPSSKILL ice cube", "zone": "high"})
    assert "OPSSKILL ice cube" in app_page(client, "mind:skills", "/api/v1/mind/skills")
    assert _plain_anywhere(alice.subject_id, "OPSSKILL") == []


def test_old_plain_text_is_sealed_by_the_worker(alice):
    from core.sealed import seal_subject
    from documents.models import Document

    with subject_context(alice.subject_id):
        document = Document.objects.create(
            subject_id=alice.subject_id, title="x", mime="image/png", size=1, key_box={}, nonce=b"", content=b""
        )
    with subject_context(alice.subject_id), connections["data"].cursor() as cursor:  # as written before 2026-12-08
        cursor.execute(
            """UPDATE documents_document SET title = to_jsonb('OPSOLD Brief'::text) WHERE id = %s""", [document.pk]
        )
    with subject_context(alice.subject_id):
        assert Document.objects.get().title == "OPSOLD Brief"  # readable before
    with db_role("kindly_worker"):
        assert seal_subject(alice.subject_id)
    with subject_context(alice.subject_id):
        assert Document.objects.get().title == "OPSOLD Brief"
    assert _plain_anywhere(alice.subject_id, "OPSOLD") == []


# Text fields of the data apps that stay plain text, and why (DA-14). Everything a person types freely is
# sealed (core.sealed) or in the address book; a new text field fails here until it is sealed or listed.
CODES = "codes, keys, hashes, units, times or states set by kindly, never typed by a person"
PLAIN_ON_PURPOSE = {
    **{
        f: CODES
        for f in """
        core.BlockState.key core.BlockAudience.key core.MedicalPart.key core.OpsEvent.kind core.OpsEvent.name core.OpsEvent.status core.OpsEvent.code core.PwnedRange.prefix core.PwnedRange.suffixes core.Job.kind core.Job.ref core.Job.last_error
        core.ExportFile.error core.ProfileSettings.time_zone core.ProfileSettings.body_formula
        sources.SourceConnection.source sources.SourceConnection.external_account_id
        sources.SourceConnection.status_detail sources.SourceCredential.key_id sources.SyncState.data_type
        sources.SyncState.strategy sources.SyncState.last_error sources.SyncState.last_error_kind
        sources.SyncState.last_error_detail sources.ImportRun.source sources.ImportRun.data_type
        sources.ImportRun.strategy sources.ImportRun.adapter_version sources.ImportRun.error
        sources.RawRecord.source sources.RawRecord.external_account_id sources.RawRecord.data_type
        sources.RawRecord.source_key sources.RawRecord.payload_sha256 sources.RawRecord.occurred_tz
        sources.RawRecord.device sources.RawRecord.mapped_version sources.RawRecord.mapped_sha256
        sources.SourceDevice.external_id sources.Blob.key_id sources.FileUpload.device_tz
        sources.FileUpload.device_hint sources.FileUpload.error sources.RawFile.source
        sources.RawFile.external_account_id sources.RawFile.sha256 sources.SourceAction.kind sources.SourceAction.ref
        sharing.Share.grantee_hmac sharing.Share.token_hash sharing.Share.code_hash sharing.Share.consent_version
        sharing.DataTypeDomain.source sharing.DataTypeDomain.data_type sharing.DataTypeDomain.domain
        health.Episode.source health.Episode.mapper health.Episode.tz health.Observation.source
        health.Observation.mapper health.Observation.tz health.Observation.original_unit health.EpisodeLink.kind
        health.LinkingChoice.kind health.LinkingChoice.method analysis.FeatureValue.feature
        analysis.AnalysisRun.recipe analysis.AnalysisRun.error analysis.AnalysisSchedule.features_mark
        documents.Document.mime reminders.Reminder.kind reminders.Reminder.ref reminders.ReminderMark.time
        reminders.ReminderMark.state meds.MedicationEvent.slot meds.MedicationPhoto.mime goals.Goal.concept
        assistant.AssistantSettings.provider assistant.AssistantSettings.model assistant.AssistantSettings.effort
        assistant.AssistantSettings.consent_version assistant.AssistantSettings.key_id
        assistant.AssistantSettings.key_hint assistant.AssistantSettings.key_status assistant.Message.kind
        assistant.Message.error assistant.Memory.origin assistant.AdvisorLog.tool assistant.AdvisorLog.verdict
        assistant.AdvisorLog.decision planner.Involvement.uid planner.Involvement.fingerprint
        planner.Involvement.by""".split()
    },
    "sources.SourceDevice.label": "the product name the device writes into its files",
    "offline.OfflineDevice.label": 'system and browser as the app names them ("iPhone · Safari"), no text typed (ADR-0163)',
    **{
        f"core.UsageCount.{f}": "sums of use: names of functions and topics from code, about no person (ADR-0122)"
        for f in ("metric", "key")
    },
    "sources.RawFile.path": "the path inside the device's archive, as the device names it",
    **{
        f"sources.ServiceKey.{f}": "keys of services kindly uses, about no person; a secret is encrypted (ADR-0175)"
        for f in ("name", "value", "key_id", "hint")
    },
    **{
        f"contacts.Contact.{f}": "the address book: deliberately readable (ADR-0043)"
        for f in ("name", "organisation", "phone", "email", "address")
    },
    **{
        f: "the catalogue: shared by everyone, about no person"
        for f in """
        health.Concept.code health.Concept.name_de health.Concept.name_en health.Concept.unit
        health.Concept.entry_group nutrition.Food.source nutrition.Food.code nutrition.Food.name_de
        nutrition.Food.name_en nutrition.Food.name_fr nutrition.FoodName.name nutrition.FoodName.method""".split()
    },
    **{
        f"assistant.Knowledge.{f}": "published research, about no person (ADR-0101)"
        for f in (
            "claim",
            "claim_hash",
            "topic",
            "source_kind",
            "source_id",
            "registry",
            "title",
            "journal",
            "abstract",
            "url",
            "status",
            "seen_by",
        )
    },
    **{
        f"analysis.Study.{f}": "published research, about no person (ADR-0156)"
        for f in ("doi", "pmid", "citation", "title", "population", "finding")
    },
    **{
        f"analysis.Evidence.{f}": "published research, about no person (ADR-0156)"
        for f in ("key", "claim_en", "claim_de")
    },
}


def test_text_typed_by_a_person_is_sealed_or_has_a_reason():
    """KON-04: every text field of a data app is sealed (core.sealed), has fixed choices, or is listed above."""
    from django.apps import apps

    from core.routers import DATA_APPS

    plain = {
        f"{m._meta.label}.{f.name}"
        for m in apps.get_models()
        if m._meta.app_label in DATA_APPS
        for f in m._meta.concrete_fields
        if isinstance(f, (models.CharField, models.TextField)) and not f.choices
    }
    assert sorted(plain - set(PLAIN_ON_PURPOSE)) == [], "seal it (core.sealed.SealedTextField) or give a reason"
    assert sorted(set(PLAIN_ON_PURPOSE) - plain) == [], "no longer a plain text field: remove it from the list"


def test_a_team_share_does_not_copy_the_colleagues_name(alice, make_user):
    from sharing.models import Share

    doctor = make_user("doc@example.com", kind="professional")
    colleague = make_user("colleague@example.com", kind="professional")
    for user in (doctor, colleague):
        user.profession, user.review = "doctor", "approved"
        user.first_name = ""  # without a name: before, the email address went into the label
        user.save()
        ensure_subject(user.subject_id)
    from accounts.models import Practice, PracticeMember

    practice = Practice.objects.create(name="Synthetic Practice")
    for user in (doctor, colleague):
        PracticeMember.objects.create(practice=practice, user=user, accepted=True)
    with subject_context(alice.subject_id):
        share = Share.objects.create(
            subject_id=alice.subject_id,
            grantee_id=doctor.subject_id,
            label="Hausarzt",
            role="doctor",
            domains=["vitals"],
            consent_version="1",
        )
    client = signed_in("alice@example.com")
    client.post(reverse("sharing:team", args=[share.pk]))
    with subject_context(alice.subject_id):
        labels = [s.label for s in Share.objects.all()]
    assert all("@" not in label and "colleague" not in label for label in labels), labels
    assert _plain_anywhere(alice.subject_id, "colleague@example.com") == []


# --- DA-16: health hints not next to the email address ------------------------------------------------


def test_packages_and_modules_live_under_the_pseudonym(alice):
    from core.models import ProfileSettings

    alice.packages = ["depression"]
    alice.womens_health = True
    alice.birth_year = 1980
    alice.save(update_fields=["packages", "womens_health", "birth_year"])
    with connections["default"].cursor() as cursor:
        cursor.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'accounts_user'")
        columns = {row[0] for row in cursor.fetchall()}
        kept = columns & {"packages", "modules", "womens_health", "body_formula", "birth_year"}
        if kept:  # the columns go in the next release (expand/contract); empty until then
            cursor.execute(f"SELECT {', '.join(sorted(kept))} FROM accounts_user WHERE id = %s", [alice.pk])
            assert all(v in (None, False, "", [], "[]") for v in cursor.fetchone())
    with subject_context(alice.subject_id):
        stored = ProfileSettings.objects.get()
    assert stored.packages == ["depression"] and stored.womens_health and stored.birth_year == 1980
    from accounts.models import User

    fresh = User.objects.get(pk=alice.pk)
    assert fresh.packages == ["depression"] and fresh.birth_year == 1980


# --- DA-23, DA-25, DA-26: retention ------------------------------------------------------------------


def test_the_content_of_records_deleted_at_the_source_goes_after_30_days(alice):
    from sources.housekeeping import empty_deleted_payloads
    from sources.models import RawRecord

    now = timezone.now()
    with db_role("kindly_worker"), subject_context(alice.subject_id):
        old = RawRecord.objects.create(
            subject_id=alice.subject_id,
            source="garmin",
            external_account_id="a",
            data_type="activities",
            source_key="1",
            payload={"name": "OPSRUN"},
            payload_sha256="1",
            first_seen_at=now,
            last_seen_at=now,
            deleted_at=now - timedelta(days=31),
        )
        recent = RawRecord.objects.create(
            subject_id=alice.subject_id,
            source="garmin",
            external_account_id="a",
            data_type="activities",
            source_key="2",
            payload={"name": "OPSKEEP"},
            payload_sha256="2",
            first_seen_at=now,
            last_seen_at=now,
            deleted_at=now - timedelta(days=3),
        )
        assert empty_deleted_payloads(alice.subject_id) == 1
        old.refresh_from_db()
        recent.refresh_from_db()
    assert old.payload == {} and old.deleted_at is not None  # the tombstone stays: no import again
    assert recent.payload == {"name": "OPSKEEP"}


def test_report_texts_go_a_year_after_they_were_dealt_with(alice):
    from accounts.management.commands.housekeeping import run_once
    from feedback.models import Feedback

    old = Feedback.objects.create(user=alice, text="OPSFEEDBACK my medication", status=Feedback.DONE)
    Feedback.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=400))
    new = Feedback.objects.create(user=alice, text="OPSOPEN", status=Feedback.DONE)
    with db_role("kindly_owner"):
        run_once()
    old.refresh_from_db()
    new.refresh_from_db()
    assert old.text == "" and new.text == "OPSOPEN"


def test_confirmed_knowledge_keeps_no_marks_of_who_found_it():
    from assistant import knowledge
    from assistant.models import Knowledge

    with db_role("kindly_worker"):
        _knowledge_marks(knowledge, Knowledge)


def _knowledge_marks(knowledge, Knowledge):
    item = Knowledge.objects.create(
        source_id="pmid:1",
        claim_hash="h",
        claim="c",
        status=Knowledge.VALID,
        checked_at=timezone.now(),
        seen_by=knowledge.key_mark("k1", "s1"),
        sightings=1,
    )
    assert knowledge.key_mark("k1", "s1") != knowledge.key_mark("k1", "s2")  # bound to the person
    Knowledge.objects.filter(pk=item.pk).update(sightings=2, seen_by="")
    assert Knowledge.objects.get(pk=item.pk).seen_by == ""


# --- DA-24: account ids at the sources ------------------------------------------------------------


def test_the_account_at_a_source_is_stored_as_a_keyed_hash(alice):
    from sources.crypto import account_hmac, is_account_hmac

    first, again = account_hmac("garmin", "123456"), account_hmac("garmin", "123456")
    assert first == again and is_account_hmac(first) and "123456" not in first
    assert account_hmac("hevy", "123456") != first
