"""
Topic "pain and complaints" and early warning signs (ADR-0054). All values
synthetic.
"""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import start_page, switch_on
from core.rls import subject_context
from health.models import Observation
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def test_pain_topic_values_belong_to_the_body(client, alice):
    from sharing.models import DataTypeDomain

    switch_on(client, "pain")
    from mind.diary import save

    with subject_context(alice.subject_id):
        save(alice.subject_id, kind="moment", moment=timezone.now(), ratings={"pain.now": 64}, texts={})
        assert Observation.objects.get(concept_id="kindly:body.pain").value == 64
    assert DataTypeDomain.objects.filter(source="kindly", data_type="mind_pain", domain="body").exists()


def test_early_signs_need_two_together(client, alice, settings):
    settings.KINDLY_MIND_EARLY_HINTS = True  # off until a lawyer has looked at it (ADR-0106)
    from mind.diary import save
    from mind.early import signs

    today = timezone.localdate()
    now = timezone.now()
    with subject_context(alice.subject_id):
        for back in range(3, 31):  # four weeks of good mood before
            save(
                alice.subject_id,
                kind="moment",
                moment=now - timedelta(days=back),
                ratings={"general.mood": 70},
                texts={},
            )
        for back in range(0, 3):  # three low days
            save(
                alice.subject_id,
                kind="moment",
                moment=now - timedelta(days=back),
                ratings={"general.mood": 35},
                texts={},
            )
        one = signs(alice.subject_id, today)
    assert one == []  # one sign alone: no hint
    with subject_context(alice.subject_id):
        for back in range(0, 4):
            save(
                alice.subject_id,
                kind="day",
                moment=now - timedelta(days=back),
                day=today - timedelta(days=back),
                ratings={"tension.tension_max": 85},
                texts={},
            )
        two = signs(alice.subject_id, today)
    assert len(two) == 2
    client.post(reverse("mind:early_toggle"))  # the person switches the hints on (off at first, ADR-0106)
    page = start_page(client)
    assert "Deine Einträge haben sich gemeinsam verändert" in page
    client.post(reverse("mind:early_toggle"))
    assert "Deine Einträge haben sich gemeinsam verändert" not in start_page(client)
