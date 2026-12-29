"""
Muscle soreness on a body map (ADR-0081). Synthetic people and workouts.
"""

from datetime import datetime, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import db_role, start_page
from core.rls import ensure_subject, subject_context
from health import own, soreness
from home import widgets as W
from modules.service import apply
from sources.models import RawRecord
from sources.sync import payload_hash
from test_health import observations
from test_sharing import signed_in


@pytest.fixture
def sam(make_user):
    user = make_user("sam@example.com")
    ensure_subject(user.subject_id)
    apply(user, {"training"})
    return user


def _hevy(user, data_type, key, payload, occurred_at=None):
    now = timezone.now()
    with db_role("kindly_worker"), subject_context(user.subject_id):  # Hevy's records come from the worker
        RawRecord.objects.create(
            subject_id=user.subject_id,
            source="hevy",
            external_account_id="synthetic",
            data_type=data_type,
            source_key=key,
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=occurred_at,
            first_seen_at=now,
            last_seen_at=now,
        )


@pytest.mark.django_db
def test_the_body_map_is_on_the_start_page_and_saves_the_groups(sam):
    client = signed_in("sam@example.com")
    with subject_context(sam.subject_id):
        from home.models import HomeLayout

        HomeLayout.objects.filter(subject_id=sam.subject_id).delete()
    html = start_page(client)
    assert '"kind": "soreness"' in html and '"key": "quads"' in html and '"key": "hamstrings"' in html
    response = client.post(reverse("home:soreness"), {"quads": "3", "calves": "1", "chest": "7", "abs": "x"})
    assert response.status_code == 302
    values = observations(sam)
    assert values["kindly:soreness.quads"].value == 3 and values["kindly:soreness.calves"].value == 1
    assert values["kindly:soreness.max"].value == 3
    assert "kindly:soreness.chest" not in values and "kindly:soreness.abs" not in values  # out of range, not a number
    with subject_context(sam.subject_id):
        levels = soreness.today(sam.subject_id, timezone.localdate())
    assert levels["quads"] == 3 and levels["calves"] == 1 and levels["chest"] == 0
    found = client.get("/api/v1/home/start").json()
    shown = next(w for w in found["widgets"] if w["type"] == "soreness")["body"]["map"]
    assert {m["key"]: m["level"] for m in shown["muscles"]}["quads"] == 3  # shown again as saved


@pytest.mark.django_db
def test_a_day_without_soreness_is_recorded_too(sam):
    client = signed_in("sam@example.com")
    client.post(reverse("home:soreness"), {})
    assert observations(sam)["kindly:soreness.max"].value == 0


@pytest.mark.django_db
def test_groups_trained_yesterday_come_from_hevy(sam):
    yesterday = timezone.localdate() - timedelta(days=1)
    start = timezone.make_aware(datetime.combine(yesterday, datetime.min.time())) + timedelta(hours=18)
    _hevy(
        sam,
        "exercise_templates",
        "T1",
        {
            "id": "T1",
            "title": "Synthetic Squat",
            "primary_muscle_group": "quadriceps",
            "secondary_muscle_groups": ["glutes"],
        },
    )
    _hevy(sam, "exercise_templates", "T2", {"id": "T2", "title": "Synthetic Row", "primary_muscle_group": "lats"})
    _hevy(sam, "exercise_templates", "T3", {"id": "T3", "title": "Synthetic Run", "primary_muscle_group": "cardio"})
    _hevy(
        sam,
        "workouts",
        "W1",
        {
            "id": "W1",
            "start_time": start.isoformat(),
            "exercises": [
                {"exercise_template_id": "T1"},
                {"exercise_template_id": "T2"},
                {"exercise_template_id": "T3"},
            ],
        },
        occurred_at=start,
    )
    _hevy(
        sam,
        "workouts",
        "W0",
        {"id": "W0", "exercises": [{"exercise_template_id": "T2"}]},
        occurred_at=start - timedelta(days=3),
    )
    with subject_context(sam.subject_id):
        assert soreness.trained(sam.subject_id, yesterday) == {"quads", "upper_back"}
        body = soreness.widget(sam.subject_id)
    marked = {m["key"] for m in body["muscles"] if m["trained"]}
    assert marked == {"quads", "upper_back"} and len(body["figures"]) == 2


def test_the_map_has_a_shape_for_every_group_and_none_on_the_manual_page():
    drawn = {key for shapes in soreness.SHAPES.values() for key, _svg in shapes}
    assert drawn == set(soreness.KEYS)
    assert all(soreness.code(k) in own.NOT_HERE for k in (*soreness.KEYS, "max"))
    assert set(soreness.HEVY.values()) <= set(soreness.KEYS)


def test_new_start_pages_with_training_get_the_body_map():
    choices = {"concepts": [], "features": [], "default_values": [], "default_chart": [], "boards": {}}
    assert not any(w["type"] == "soreness" for w in W.defaults(choices))
    assert any(w["type"] == "soreness" for w in W.defaults({**choices, "soreness": True}))


@pytest.mark.django_db
def test_each_day_starts_empty_and_earlier_days_can_be_opened(sam):
    """request, 2026-12-07: when it was entered, a fresh map every day, arrows to earlier days."""
    client = signed_in("sam@example.com")
    yesterday = timezone.localdate() - timedelta(days=1)
    answer = client.post(reverse("home:soreness"), {"quads": "2", "day": yesterday.isoformat()})
    assert f"sore={yesterday.isoformat()}" in answer.url
    with subject_context(sam.subject_id):
        assert soreness.today(sam.subject_id, yesterday)["quads"] == 2
        assert soreness.today(sam.subject_id, timezone.localdate()) == {}  # today starts empty
        shown = soreness.widget(sam.subject_id, yesterday)
    assert shown["entered"] is not None and shown["next_is_today"] and not shown["is_today"]
    earlier = client.get(f"/api/v1/health/soreness/{yesterday.isoformat()}").json()  # the app's arrows ask this
    assert earlier["entered"] and earlier["next"] == timezone.localdate().isoformat()
    with subject_context(sam.subject_id):
        assert soreness.widget(sam.subject_id, timezone.localdate() + timedelta(days=3))["is_today"]  # never ahead
