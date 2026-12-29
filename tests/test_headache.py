"""
Headache diary (Zielgruppen Z3, ADR-0125). Synthetic data only.
"""

from datetime import timedelta

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, login, report_page

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def _client(make_user, email="head@example.com"):
    from modules import service

    user = make_user(email, modules=["diary"], view_mode="simple")
    service.add_package(user, "headache")
    client = Client()
    login(client, email)
    return user, client


def test_an_attack_becomes_the_days_values_and_the_medication_is_noted_as_taken(make_user):
    from core.rls import subject_context
    from health.models import Observation
    from meds import service as meds
    from meds.models import TAKEN, MedicationEvent

    user, client = _client(make_user)
    with subject_context(user.subject_id):
        med = meds.save(
            user.subject_id,
            None,
            {
                "name": "Synthotriptan",
                "strength": "50 mg",
                "dose": "1",
                "reason": "",
                "note": "",
                "form": "tablet",
                "times": [],
                "as_needed": True,
                "remind": False,
            },
        )
    day = timezone.localdate()
    client.post(
        reverse("headache:index"),
        {
            "day": day.isoformat(),
            "start": "07:30",
            "hours": "5",
            "strength": "7",
            "kind": "migraine",
            "symptom": ["nausea", "light"],
            "med": str(med.uid),
            "effect": "2",
        },
    )
    client.post(reverse("headache:index"), {"day": day.isoformat(), "strength": "4"})
    with subject_context(user.subject_id):
        values = dict(
            Observation.objects.filter(subject_id=user.subject_id, day=day).values_list("concept_id", "value")
        )
        taken = MedicationEvent.objects.filter(medication=med, kind=TAKEN, day=day).count()
    assert values["kindly:headache.attacks"] == 2 and values["kindly:headache.strength"] == 7
    assert values["kindly:headache.acute"] == 1 and values["kindly:headache.hours"] == 5 and taken == 1
    page = app_page(client, "headache:index", "/api/v1/headache")
    assert '"acute_days": 1' in page and "Synthotriptan" in page and "Übelkeit" in page
    shown = client.get("/api/v1/headache").json()
    assert len(shown["attacks"]) == 2 and all("Stärke" in a for a in shown["attacks"])
    assert client.delete(f"/api/v1/headache/{shown['day']}/1").json()["saved"] is True
    assert len(client.get("/api/v1/headache").json()["attacks"]) == 1
    refused = client.post("/api/v1/headache", {"strength": "40"}, content_type="application/json").json()
    assert refused["saved"] is False  # 0 to 10


def test_without_the_switch_no_hints_only_the_analyses(make_user, settings):
    from core.rls import subject_context
    from headache.service import add_attack, hints

    user, client = _client(make_user)
    today = timezone.localdate()
    with subject_context(user.subject_id):
        for i in range(0, 60, 6):
            add_attack(user.subject_id, today - timedelta(days=i), {"strength": 6})
        assert hints(user.subject_id, today) == []
    page = app_page(client, "headache:index", "/api/v1/headache")
    assert '"hints": []' in page  # the page then points to the analyses
    assert not settings.KINDLY_HEADACHE_TRIGGER_HINTS


def test_with_the_switch_a_descriptive_hint_never_a_forecast(make_user, settings):
    from datetime import datetime, time
    from types import SimpleNamespace

    from core.rls import subject_context
    from headache.service import add_attack, hints
    from health.own import save

    settings.KINDLY_HEADACHE_TRIGGER_HINTS = True
    user, client = _client(make_user)
    today = timezone.localdate()
    with subject_context(user.subject_id):
        for i in range(1, 80):
            day = today - timedelta(days=i)
            attack = i % 7 == 0
            save(
                SimpleNamespace(user=user),
                "sleep",
                {"loinc:93832-4": 5.5 if attack else 7.4 + (i % 3) * 0.1},
                datetime.combine(day, time(8)),
                warn=False,
            )
            if attack:
                add_attack(user.subject_id, day, {"strength": 6})
        found = hints(user.subject_id, today)
    assert any(h["key"] == "sleep" and not h["higher"] for h in found)
    page = app_page(client, "headache:index", "/api/v1/headache")
    assert "weniger geschlafen" in page  # the app adds: a pattern, no cause and no forecast


def test_the_report_for_neurology(make_user):
    from core.rls import subject_context
    from headache.service import add_attack

    user, client = _client(make_user)
    with subject_context(user.subject_id):
        add_attack(user.subject_id, timezone.localdate() - timedelta(days=2), {"strength": 5, "med": "other"})
    page = report_page(client, "?for=neurology")
    assert "Bogen für die Neurologie" in page and "Akutmittel an 1 Tag" in page or "Akutmittel an 1 Tagen" in page


def test_a_day_without_headache_is_an_explicit_zero(make_user):
    """ADR-0165: "no headache" is not the same as "nothing noted"; only days with attacks count in the months."""
    from core.rls import subject_context
    from headache import service
    from health.models import Observation

    user, client = _client(make_user)
    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    said = client.post("/api/v1/headache/free", {"day": str(yesterday), "free": True}, content_type="application/json")
    assert said.json()["saved"] is True
    client.post("/api/v1/headache", {"day": str(today), "strength": "5"}, content_type="application/json")
    with subject_context(user.subject_id):
        values = dict(Observation.objects.filter(concept_id="kindly:headache.attacks").values_list("day", "value"))
        assert values == {yesterday: 0, today: 1}
        [month] = [m for m in service.months(user.subject_id, today) if m["month"] == today.replace(day=1)]
        assert month["days"] == 1 and month["attacks"] == 1
        assert service.is_free(user.subject_id, yesterday) and not service.mark_free(user.subject_id, today)
    page = client.get(f"/api/v1/headache?d={yesterday}").json()
    assert page["free"] is True and page["attacks"] == []
    client.post("/api/v1/headache/free", {"day": str(yesterday), "free": False}, content_type="application/json")
    with subject_context(user.subject_id):
        assert not Observation.objects.filter(concept_id="kindly:headache.attacks", day=yesterday).exists()
