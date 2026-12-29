"""
Recovery together with a counselling service (Zielgruppen Z10, ADR-0132): behind KINDLY_RECOVERY, only with a
share to addiction counselling, no public entrance, no forecast. Synthetic data only.
"""

import pytest
from django.test import Client
from django.urls import reverse

from conftest import app_page, login

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def _counsellor(make_user):
    pro = make_user("counsel@example.com", kind="professional")
    pro.profession, pro.first_name, pro.review = "addiction", "Beratung", "approved"
    pro.save()
    return pro


def _share(person, pro):
    from conftest import db_role
    from core.rls import ensure_subject, subject_context
    from sharing.models import Share

    ensure_subject(person.subject_id)
    with db_role("kindly_owner"), subject_context(person.subject_id):
        return Share.objects.create(
            subject_id=person.subject_id,
            grantee_id=pro.subject_id,
            grantee_hmac="0" * 64,
            label="Synthetic",
            role="doctor",
            domains=["consumption", "mind_urges"],
            items=["values", "suggest_plan"],
            consent_version="share-consent/1",
        )


def test_off_by_default_nowhere_offered_and_no_public_page(make_user, settings):
    from core.modules import offered_packages, switched_off
    from modules import service

    assert not settings.KINDLY_RECOVERY
    assert "recovery" not in offered_packages() and "recovery" in switched_off()
    person = make_user("rec@example.com", modules=["diary"])
    pro = _counsellor(make_user)
    _share(person, pro)
    service.add_package(person, "recovery")
    person.refresh_from_db()
    assert "recovery" not in person.modules
    assert Client().get(reverse("public:topic", args=["recovery"])).status_code == 404
    client = Client()
    login(client, "rec@example.com")
    assert client.get(reverse("start_topic", args=["recovery"])).status_code == 404
    assert client.get(reverse("recovery:index")).status_code in (302, 404)


def test_with_the_switch_only_together_with_counselling(make_user, settings):
    from core.rls import ensure_subject, subject_context
    from modules import service

    settings.KINDLY_RECOVERY = True
    person = make_user("rec@example.com", modules=["diary"])
    ensure_subject(person.subject_id)
    with subject_context(person.subject_id):  # as every change of modules runs: in the person's context
        service.add_package(person, "recovery")
    person.refresh_from_db()
    assert "recovery" not in person.modules  # no counselling yet: no self-start
    pro = _counsellor(make_user)
    _share(person, pro)
    with subject_context(person.subject_id):
        service.add_package(person, "recovery")
    person.refresh_from_db()
    assert "recovery" in person.modules


def test_entries_and_the_plan_are_kept_and_the_plan_encrypted(make_user, settings):
    from core.rls import subject_context
    from health.models import Observation
    from mind.models import MindSettings
    from modules import service

    settings.KINDLY_RECOVERY = True
    person = make_user("rec@example.com", modules=["diary"])
    _share(person, _counsellor(make_user))
    with subject_context(person.subject_id):
        service.add_package(person, "recovery")
    client = Client()
    login(client, "rec@example.com")
    client.post(reverse("recovery:index"), {"used": "0"})
    client.post(reverse("recovery:index"), {"craving": "3"})
    client.post(reverse("recovery:plan"), {"signs": "Synthetische Warnzeichen", "people": "Beratung Synthetic"})
    with subject_context(person.subject_id):
        codes = set(Observation.objects.filter(subject_id=person.subject_id).values_list("concept_id", flat=True))
        stored = MindSettings.objects.get(subject_id=person.subject_id).relapse
    assert {"kindly:recovery.used", "kindly:mind.urge_substance"} <= codes
    assert "Synthetische" not in str(stored)
    page = app_page(client, "recovery:plan", "/api/v1/recovery/plan")
    assert "Synthetische Warnzeichen" in page
    shown = client.get("/api/v1/recovery").json()
    assert shown["has_plan"] is True and len(shown["course"]) == 14 and shown["course"][0]["text"] != "–"
    noted = client.post("/api/v1/recovery", {"used": False, "craving": 9}, content_type="application/json")
    assert noted.json()["saved"] is True  # a craving outside 0 to 5 is simply not taken
