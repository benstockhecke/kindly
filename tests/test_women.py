"""
Women's health (ADR-0053): only when switched on; the day's entry as
values; cycle estimate; week of pregnancy and checkups. All values synthetic.
"""

from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, women_page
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


def _on(user):
    user.womens_health = True
    user.modules = [*user.modules, "cycle", "pregnancy", "menopause"]
    user.save(update_fields=["womens_health", "modules"])


def test_only_when_switched_on(client, alice):
    assert client.get(reverse("women:index")).status_code == 302  # the module is off
    assert reverse("women:index") not in client.get(reverse("health:index")).content.decode()
    _on(alice)
    assert client.get(reverse("women:index")).status_code == 200
    assert reverse("women:index") in [t["href"] for t in client.get("/api/v1/home/topics").json()["tiles"]]  # a topic
    assert reverse("women:index") in app_page(client, "entry", "/api/v1/home/entry")


def test_a_day_entry_and_the_cycle_estimate(client, alice):
    _on(alice)
    today = timezone.localdate()
    for start in (today - timedelta(days=58), today - timedelta(days=30), today - timedelta(days=2)):
        client.post(
            reverse("women:index"), {"day": (start - timedelta(days=1)).isoformat(), "bleeding": "1"}
        )  # spotting
        for i in range(4):
            client.post(
                reverse("women:index"),
                {"day": (start + timedelta(days=i)).isoformat(), "bleeding": "3" if i < 2 else "2", "cramps": "1"},
            )
    from women.cycle import summary

    with subject_context(alice.subject_id):
        found = summary(alice.subject_id, today)
        assert Observation.objects.filter(concept_id="kindly:women.bleeding").count() == 14  # no future days
    assert [p["start"] for p in found["periods"]] == [
        today - timedelta(days=58),
        today - timedelta(days=30),
        today - timedelta(days=2),
    ]
    assert found["lengths"] == [28, 28] and found["typical"] == 28 and found["period_days"] == 4
    assert found["day_of_cycle"] == 3 and found["next"] == today + timedelta(days=26)
    page = client.get("/api/v1/women").json()
    assert page["cycle"]["known"] and page["cycle"]["lines"][0].startswith("Tag 3 des Zyklus")
    # the calendar: every day with its state, which the app says in words (ADR-0086; frontend/: women)
    days = [d for week in page["calendar"]["weeks"] for d in week]
    assert len(page["calendar"]["weekdays"]) == 7 and sum(d["today"] for d in days) == 1
    assert {d["state"] for d in days} >= {"period", ""}


def test_pregnancy_week_and_checkups(client, alice):
    from women.pregnancy import checkups, week

    due = date(2027, 5, 1)
    info = week(due, date(2026, 12, 4))
    assert (info["weeks"], info["days"], info["trimester"]) == (18, 6, 2)
    assert [c["first"] for c in checkups(due, date(2026, 12, 4))] == [9, 19, 24, 29, 36]
    _on(alice)
    client.post(reverse("women:index"), {"action": "settings", "phase": "pregnant", "lmp": "2026-08-01"})
    page = women_page(client)
    assert "Zweites Ultraschall-Screening" in page and '"phase": "pregnant"' in page
    from women.service import settings

    with subject_context(alice.subject_id):
        assert settings(alice.subject_id)["due"] == date(2027, 5, 8)
        from women.models import WomenSettings

        assert "pregnant" not in str(WomenSettings.objects.get().box)  # encrypted
    client.post(reverse("women:to_calendar"), {"day": "2027-01-01", "label": "Synthetic screening"})
    with subject_context(alice.subject_id):
        from planner.models import PlanEntry

        assert PlanEntry.objects.get().day == date(2027, 1, 1)


def test_menopause_entries(client, alice):
    _on(alice)
    client.post(reverse("women:index"), {"action": "settings", "phase": "menopause"})
    client.post(
        reverse("women:index"), {"day": timezone.localdate().isoformat(), "hot_flushes": "6", "night_sweats": "2"}
    )
    with subject_context(alice.subject_id):
        values = dict(Observation.objects.values_list("concept_id", "value"))
    assert values["kindly:women.hot_flushes"] == 6 and values["kindly:women.night_sweats"] == 2


def test_womens_health_over_the_api(client, alice, make_user):
    def send(method, path, body=None, who=client):
        return getattr(who, method)(f"/api/v1/women{path}", body or {}, content_type="application/json")

    assert client.get("/api/v1/women").status_code == 404  # off
    assert send("put", "/day", {"bleeding": 2}).status_code == 404
    _on(alice)
    today = timezone.localdate()
    later = (today + timedelta(days=3)).isoformat()
    assert send(
        "put", "/day", {"day": later, "bleeding": 9, "symptoms": ["headache", "nonsense"], "bbt": "36,45"}
    ).json()["saved"]
    shown = client.get("/api/v1/women").json()
    assert shown["day"] == today.isoformat()  # never a day to come
    assert (
        shown["entry"]["bleeding"] is None
        and shown["entry"]["symptoms"] == ["headache"]
        and shown["entry"]["bbt"] == "36,45"
    )
    assert send("put", "/settings", {"phase": "pregnant", "lmp": "2026-08-01"}).json()["saved"] is True
    pregnant = client.get("/api/v1/women").json()
    assert pregnant["phase"] == "pregnant" and pregnant["due"] == "2027-05-08" and pregnant["calendar"] is None
    first = next(c for c in pregnant["pregnancy"]["checkups"] if not c["past"])
    assert send("post", "/calendar", {"day": first["day"], "label": first["label"]}).json()["saved"] is True
    assert first["label"] in str(client.get("/api/v1/calendar", {"d": first["day"]}).json())
    make_user("bob@example.com")
    assert signed_in("bob@example.com").get("/api/v1/women").status_code == 404
