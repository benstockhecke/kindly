"""
"What could do you good today" (Zielgruppen Z4, stage A; ADR-0126). Synthetic data only.
"""

from datetime import datetime, time
from types import SimpleNamespace

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import login

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def _person(make_user):
    from modules import service

    user = make_user("fit@example.com", modules=["diary"])
    service.add_package(user, "fitness")
    client = Client()
    login(client, "fit@example.com")
    return user, client


def test_the_card_asks_first_and_the_own_answer_comes_first(make_user):
    from core.rls import subject_context
    from health.own import save
    from health.readiness import options

    user, client = _person(make_user)
    asked = client.get("/api/v1/home/topics/fitness").json()["good_today"]
    assert asked["feel"] is None and asked["options"] == [] and len(asked["feelings"]) >= 3  # the own answer first
    today = timezone.localdate()
    with subject_context(user.subject_id):
        # clear muscle soreness today and training minutes: the data lean towards rest
        save(
            SimpleNamespace(user=user),
            "training",
            {"kindly:soreness.quads": 3, "kindly:soreness.max": 3},
            datetime.combine(today, time(7)),
            warn=False,
        )
    client.post(reverse("health:training_feel"), {"feel": "4", "next": reverse("theme_fitness")})
    with subject_context(user.subject_id):
        found = options(user.subject_id, today)
    assert found["feel"] == 4 and found["options"][0]["key"] == "planned"  # the own answer leads
    client.post(reverse("health:training_feel"), {"feel": "0", "next": reverse("theme_fitness")})
    with subject_context(user.subject_id):
        found = options(user.subject_id, today)
    assert [o["key"] for o in found["options"]] == ["rest", "walk"]
    card = str(client.get("/api/v1/home/topics/fitness").json()["good_today"])
    said = client.post("/api/v1/health/training-feel", {"feel": 3}, content_type="application/json").json()
    assert said["saved"] is True and client.get("/api/v1/home/topics/fitness").json()["good_today"]["feel"] == 3
    client.post("/api/v1/health/training-feel", {"feel": 0}, content_type="application/json")
    card = str(client.get("/api/v1/home/topics/fitness").json()["good_today"])
    for word in ("darfst nicht", "Ampel", "Krankheit", "Depression", "Therapie"):
        assert word not in card


def test_the_assistant_gets_only_the_reasons_of_its_areas(make_user):
    from assistant.data import Tools
    from core.rls import subject_context
    from health.readiness import for_assistant

    user, client = _person(make_user)
    with subject_context(user.subject_id):
        tools = Tools(user.subject_id, ["training"])
        assert "get_training_options" in {t["name"] for t in tools.available()}
        assert "get_training_options" not in {t["name"] for t in Tools(user.subject_id, ["sleep"]).available()}
        found = for_assistant(user.subject_id, timezone.localdate(), {"training"})
    assert all("HRV" not in r and "geschlafen" not in r for r in found["reasons_rest"])
    assert "rule" in found and "feeling_today" in found
