"""
Reports per field (Zielgruppen Z0.5, ADR-0122): versions of the report for an appointment. Synthetic data only.
"""

from datetime import datetime, time, timedelta
from types import SimpleNamespace

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import calendar_week, login, report_page

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def _person(make_user, modules):
    from core.rls import ensure_subject, subject_context
    from health.own import save

    user = make_user("report@example.com", modules=modules)
    ensure_subject(user.subject_id)
    with subject_context(user.subject_id):
        for i in range(1, 20):
            moment = datetime.combine(timezone.localdate() - timedelta(days=i), time(8))
            save(SimpleNamespace(user=user), "sleep", {"loinc:93832-4": 6.9}, moment, warn=False)
            save(
                SimpleNamespace(user=user),
                "breathing",
                {"kindly:cpap.usage": 330, "kindly:cpap.ahi": 3.1},
                moment,
                warn=False,
            )
    client = Client()
    login(client, "report@example.com")
    return client


def test_a_version_per_field_shows_its_title_values_and_sections(make_user):
    client = _person(make_user, ["visit", "cpap", "sleep", "meds"])
    page = report_page(client, "?for=sleeplab")
    assert "Bogen für das Schlaflabor" in page and "CPAP-Nutzung" in page
    assert "6 h 54 min" in page  # durations as people say them
    assert "Medikamente" in page and "Laborwerte" not in page
    general = report_page(client)
    assert "Gesundheitsbericht" in general and '{"key": "sleeplab", "title": ' in general  # offered


def test_a_version_of_a_topic_that_is_off_is_not_offered(make_user):
    client = _person(make_user, ["visit"])
    page = report_page(client, "?for=gynaecology")
    assert "Bogen für die Gynäkologie" not in page and "Gesundheitsbericht" in page
    assert '{"key": "gynaecology"' not in page and '{"key": "general"' in page


def test_strength_training_is_a_suggestion_in_the_week_plan_never_a_duty(make_user):
    """Zielgruppen Z1: the menopause topic suggests strength training; the person takes it or declines it."""
    from core.rls import subject_context
    from planner.models import SUGGESTED, TOPIC, PlanEntry

    user = make_user("strength@example.com", modules=["menopause", "visit"])
    user.womens_health = True
    user.save()
    client = Client()
    login(client, "strength@example.com")
    assert client.get("/api/v1/women?page=menopause&tab=body").json()["body"]["strength_offer"] is True
    client.post(reverse("women:menopause"), {"action": "strength"})
    client.post(reverse("women:menopause"), {"action": "strength"})  # twice: suggested once
    with subject_context(user.subject_id):
        entries = list(PlanEntry.objects.filter(subject_id=user.subject_id))
    assert len(entries) == 2 and all(e.status == SUGGESTED and e.origin == TOPIC and e.weekly for e in entries)
    # the week of the later suggestion (Tuesday and Friday, weekly): it shows both, whatever the day of the test
    # (on a Tuesday or Wednesday the first lies in this week, the second in the next)
    week = calendar_week(client, d=max(e.day for e in entries).isoformat())
    assert week.count('"status": "suggested"') == 2 and '"suggested": 2' in week  # to accept or decline
    assert client.get("/api/v1/women?page=menopause&tab=body").json()["body"]["strength_offer"] is False
    assert client.post("/api/v1/women/strength").json()["said"][0]["text"].startswith("Der Vorschlag steht schon")


def test_the_topic_entry_of_the_day_comes_first_on_today(make_user):
    """Zielgruppen Z1: the diary first, a watch is optional; the menopause entry is the first button of "Today"."""
    from modules import service

    user = make_user("petra@example.com", view_mode="simple", modules=["diary"])
    service.add_package(user, "menopause")
    client = Client()
    login(client, "petra@example.com")
    today = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "today")["body"]
    assert today["daily"][0]["href"] == reverse("women:menopause")  # before the diary, which follows the topics
    assert today["daily"][0]["label"] == "Hitzewallungen heute" and today["diary"] == reverse("mind:diary")
