"""
Stress and mindfulness (ADR-0066): the check-in, short exercises with
"how tense" before and after, what the person's own entries show, the
self-experiments and the package. All values synthetic.
"""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, diary_page, switch_on
from core.rls import subject_context
from health.models import Observation
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com", modules=["diary", "visit", "goals", "mindfulness"])


@pytest.fixture
def client(alice):
    client = signed_in("alice@example.com")
    switch_on(client, "stress")
    return client


def _check_in(client, value, context=()):
    return client.post(
        reverse("mind:moment"),
        {"stress.now": str(value), "stress.now_set": "1", "context": list(context), "next": "stress"},
    )


def test_off_without_the_module(make_user):
    make_user("bob@example.com", modules=["diary"])
    bob = signed_in("bob@example.com")
    assert bob.get(reverse("mind:stress")).status_code in (302, 404)
    assert "stress.now" not in diary_page(bob)


def test_check_in_is_a_value_with_its_sources(client, alice):
    page = app_page(client, "mind:stress", "/api/v1/mind/stress")
    assert '"key": "stress.now"' in page and '"key": "deadlines"' in page
    response = _check_in(client, 80, ["work", "deadlines"])
    assert response.url == reverse("mind:stress")
    with subject_context(alice.subject_id):
        assert Observation.objects.get(concept_id="kindly:mind.stress").value == 80
    assert '"key": "stress.now"' in diary_page(client)  # also in the diary


def test_high_stress_points_to_the_exercises(client):
    response = _check_in(client, 85)
    page = signed_in_follow(client, response)
    assert "kurze Übungen" in page


def signed_in_follow(client, response):
    return client.get(response.url).content.decode()


def test_an_exercise_before_and_after_and_what_helps(client, alice):
    assert b'id="app"' in client.get(reverse("mind:calm_exercise", args=["space"])).content
    shown = client.get("/api/v1/mind/calm/space").json()
    assert "Atemraum" in shown["title"] and shown["steps"] and shown["minutes"] in shown["choices"]
    assert "space" in [e["key"] for e in client.get("/api/v1/mind/calm").json()]
    assert client.post("/api/v1/mind/calm/nope", {}, content_type="application/json").status_code == 404
    for before, after in ((7, 4), (6, 3)):
        client.post(
            reverse("mind:calm_exercise", args=["space"]), {"before": str(before), "after": str(after), "minutes": "3"}
        )
    client.post(reverse("mind:calm_exercise", args=["senses"]), {"minutes": "2"})  # without ratings
    from mind import calm

    with subject_context(alice.subject_id):
        found = calm.overview(alice.subject_id, timezone.localdate())
    helps = {h["exercise"].key: h for h in found["helps"]}
    assert helps["space"]["calmer"] == 3.0 and helps["senses"]["calmer"] is None and helps["senses"]["count"] == 1
    assert found["practised_minutes"] == 8 and found["practised_days"] == 1
    client.post("/api/v1/mind/calm/space", {"before": 5, "after": 5, "minutes": 600}, content_type="application/json")
    shown = client.get("/api/v1/mind/stress").json()
    assert "2 Punkte ruhiger (von 10, 3-mal bewertet)" in {h["key"]: h["text"] for h in shown["helps"]}["space"]
    assert client.get("/api/v1/mind/calm/nope").status_code == 404
    assert client.get(reverse("mind:calm_exercise", args=["nope"])).status_code == 404


def test_where_stress_comes_from(client, alice):
    for value, context in ((80, ["work"]), (75, ["work", "money"]), (20, ["friends"]), (90, ["deadlines"])):
        _check_in(client, value, context)
    from mind import calm

    with subject_context(alice.subject_id):
        found = calm.overview(alice.subject_id, timezone.localdate())
    assert [s["count"] for s in found["sources"]][0] == 2 and str(found["sources"][0]["label"]) == "Arbeit oder Studium"
    assert found["high_entries"] == 3 and found["entries"] == 4 and found["felt"] is not None


def test_self_experiments_for_stress(client):
    page = app_page(client, "mind:stress", "/api/v1/mind/stress")
    assert "?preset=mindful" in page
    assert b'id="app"' in client.get(reverse("goals:experiments") + "?preset=mindful").content
    form = client.get("/api/v1/goals/experiments?preset=mindful").json()
    assert form["preset"]["days"] == 28
    start = timezone.localdate() + timedelta(days=14)  # no entries yet
    assert form["start"] == start.isoformat() and "zwei Wochen" in form["missing"]


def test_the_package_and_the_tab():
    from modules.registry import PACKAGES

    assert set(PACKAGES["stress"].modules) == {"diary", "stress", "mindfulness", "sleep", "goals"}
