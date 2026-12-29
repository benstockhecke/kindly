"""
Drinking less (Zielgruppen Z2, ADR-0124): drinks in standard glasses, their own area, the nights next to them,
an expected connection, a calm hint only after a very heavy week. Synthetic data only.
"""

from datetime import timedelta

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, login, report_page, start_page

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def _client(make_user, email="drinks@example.com"):
    from modules import service

    user = make_user(email, modules=["diary"], view_mode="simple")
    service.add_package(user, "alcohol")
    client = Client()
    login(client, email)
    return user, client


def test_glasses_become_grams_and_standard_drinks_in_their_own_area(make_user):
    from core.rls import subject_context
    from health.models import Concept, Observation

    user, client = _client(make_user)
    day = timezone.localdate()
    client.post(reverse("consumption:alcohol"), {"day": day.isoformat(), "beer": "1", "wine": "2"})
    with subject_context(user.subject_id):
        found = dict(Observation.objects.filter(subject_id=user.subject_id, day=day).values_list("concept_id", "value"))
    assert found["kindly:alcohol.grams"] == pytest.approx(58.4) and found["kindly:alcohol.drinks"] == pytest.approx(5.8)
    assert Concept.objects.get(code="kindly:alcohol.grams").domains == ["consumption"]
    # "nothing on this day" is a day with 0 g, saved again it replaces the day
    client.post(reverse("consumption:alcohol"), {"day": day.isoformat(), "action": "none"})
    with subject_context(user.subject_id):
        assert (
            Observation.objects.get(subject_id=user.subject_id, day=day, concept_id="kindly:alcohol.grams").value == 0
        )


def test_the_page_shows_the_nights_and_no_hint_after_an_ordinary_week(make_user):
    user, client = _client(make_user)
    page = app_page(client, "consumption:alcohol", "/api/v1/consumption/alcohol")
    assert '"heavy": false' in page and '"rows": [{' in page  # the nights beside the evenings, and no hint
    home = start_page(client)
    assert reverse("consumption:alcohol") in home  # the entry of the day on "Today"


def test_a_very_heavy_week_gets_a_calm_hint_without_diagnosis(make_user):
    from consumption.service import save_entry

    user, client = _client(make_user)
    today = timezone.localdate()
    from core.rls import subject_context

    with subject_context(user.subject_id):
        for i in range(7):
            save_entry(user.subject_id, today - timedelta(days=i), {"beer": 3})
    shown = client.get("/api/v1/consumption/alcohol").json()
    assert shown["heavy"] is True  # the page then names counselling services, without judging
    saved = client.put(
        "/api/v1/consumption/alcohol",
        {"day": today.isoformat(), "glasses": {"beer": 99, "tea": 3}},
        content_type="application/json",
    )
    assert saved.json()["saved"] is True
    glasses = {g["key"]: g["count"] for g in client.get("/api/v1/consumption/alcohol").json()["glasses"]}
    assert glasses["beer"] == 30 and "tea" not in glasses  # at most thirty of a kind, known kinds only
    client.put("/api/v1/consumption/alcohol", {"day": today.isoformat(), "none": True}, content_type="application/json")
    assert client.get("/api/v1/consumption/alcohol").json()["none"] is True


def test_alcohol_in_the_evening_and_the_night_after_is_an_expected_connection():
    from analysis.features import Feature, constructed

    x = Feature("obs:kindly:alcohol.grams", "Alcohol", "g", "consumption", ("consumption",), 1, 0)
    y = Feature("obs:kindly:hrv.night_rmssd", "HRV", "ms", "vitals", ("vitals",), 1, 0)
    assert constructed(x, y, 1) is not None and constructed(y, x, 1) is None


def test_the_report_for_counselling_lists_the_weeks(make_user):
    from consumption.service import save_entry

    user, client = _client(make_user)
    from core.rls import subject_context

    with subject_context(user.subject_id):
        save_entry(user.subject_id, timezone.localdate() - timedelta(days=1), {"wine": 1})
    page = report_page(client, "?for=counselling")
    assert "Bogen für die Beratung" in page and "Getränke pro Woche" in page
