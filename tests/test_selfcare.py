"""
Self-care in midlife (ADR-0068): check-ups, blood pressure, men's health,
the sleep diary; packages by areas of life with a guided start; ready-made
self-experiments by goal. All values synthetic.
"""

from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, modules_page
from core.rls import subject_context
from health.models import Observation
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


def _client(make_user, email, modules, **fields):
    user = make_user(email, modules=modules)
    if fields:  # some live under the pseudonym (ADR-0116): set and saved through the account
        for name, value in fields.items():
            setattr(user, name, value)
        user.save(update_fields=list(fields))
    return user, signed_in(email)


def test_checkups_for_the_age_and_when_they_are_due(make_user):
    today = timezone.localdate()
    user, client = _client(make_user, "bob@example.com", ["checkups", "men"], birth_year=today.year - 52)
    page = app_page(client, "selfcare:checkups", "/api/v1/selfcare/checkups")
    assert "Darmspiegelung" in page and "Prostata" in page
    assert "Mammographie" not in page  # men's health on, women's health off
    assert "Grippeimpfung" not in page  # from 60
    client.post(
        reverse("selfcare:checkups"),
        {"action": "done", "key": "skin", "day": (today - timedelta(days=100)).isoformat()},
    )
    from selfcare.checkups import overview

    with subject_context(user.subject_id):
        found = overview(user.subject_id, user.birth_year, today, women=False, men=True)
    skin = next(r for r in found["checks"] if r["c"].key == "skin")
    assert skin["state"] == "ok" and skin["next"] > today
    assert next(r for r in found["checks"] if r["c"].key == "checkup")["state"] == "due"
    client.post(reverse("selfcare:checkup_calendar"), {"key": "checkup", "day": today.isoformat()})
    from planner.models import PlanEntry

    with subject_context(user.subject_id):
        assert PlanEntry.objects.filter(day=today, kind="appointment").count() == 1


def test_checkups_ask_for_the_year_of_birth_and_show_both_without_a_choice(make_user):
    user, client = _client(make_user, "carol@example.com", ["checkups"])
    page = app_page(client, "selfcare:checkups", "/api/v1/selfcare/checkups")
    assert '"age": null' in page and '"who": "women"' in page and '"who": "men"' in page
    done = client.post("/api/v1/selfcare/checkups/nothing/done", {}, content_type="application/json").json()
    assert done["said"] == []  # no such check-up: nothing noted
    client.post(reverse("selfcare:checkups"), {"action": "birth_year", "birth_year": "1975"})
    user.refresh_from_db()
    assert user.birth_year == 1975


def test_a_measuring_week_of_blood_pressure(make_user):
    user, client = _client(make_user, "dan@example.com", ["bloodpressure", "goals", "visit"])
    today = timezone.localdate()
    for i in range(5):
        day = today - timedelta(days=i)
        high = 160 if i == 4 else 130  # the first day of the week is left out
        client.post(
            reverse("selfcare:pressure"),
            {"day": day.isoformat(), "slot": "morning", "sys1": high, "dia1": 85, "sys2": high, "dia2": 85},
        )
        client.post(reverse("selfcare:pressure"), {"day": day.isoformat(), "slot": "evening", "sys1": 126, "dia1": 81})
    from selfcare.pressure import week

    with subject_context(user.subject_id):
        found = week(user.subject_id, today)
        assert Observation.objects.filter(concept_id="loinc:8480-6").count() == 15
    assert found["left_out"] == today - timedelta(days=4)
    assert found["average"]["sys"] == round((130 * 8 + 126 * 4) / 12) and found["average"]["n"] == 12
    page = app_page(client, "selfcare:pressure", "/api/v1/selfcare/pressure")
    assert f'"average": "{found["average"]["sys"]}/{found["average"]["dia"]}"' in page and "Weniger Salz" in page
    refused = client.post("/api/v1/selfcare/pressure", {"sys1": "400", "dia1": "80"}, content_type="application/json")
    assert refused.json()["saved"] is False  # outside what a reading can be


def test_men_s_health_entry(make_user):
    user, client = _client(make_user, "eric@example.com", ["men", "sexuality", "goals"])
    today = timezone.localdate()
    client.post(
        reverse("selfcare:men"),
        {"day": today.isoformat(), "nocturia": "2", "erection": "2", "complaint": ["weak_stream", "nonsense"]},
    )
    with subject_context(user.subject_id):
        values = dict(Observation.objects.filter(day=today).values_list("concept_id", "value"))
    assert values == {"kindly:men.nocturia": 2, "kindly:men.erection": 2}
    page = app_page(client, "selfcare:men", "/api/v1/selfcare/men")
    assert '"nocturia": 2' in page and "Schwacher Strahl (1)" in page
    assert "Wenig trinken in den zwei Stunden vor dem Schlafen" in page


def test_the_sleep_diary(make_user):
    from selfcare.days import night

    assert night({"bed": "23:00", "up": "07:00", "wake": "06:30", "latency": 30, "awake": 30}) == {
        "in_bed": 480,
        "asleep": 390,
        "efficiency": 81,
    }
    user, client = _client(make_user, "fay@example.com", ["sleepcare", "sleep", "goals"])
    today = timezone.localdate()
    for i in range(3):
        client.post(
            reverse("selfcare:sleep"),
            {
                "day": (today - timedelta(days=i)).isoformat(),
                "bed": "23:00",
                "wake": "06:30",
                "up": "07:00",
                "latency": "30",
                "awake": "30",
                "quality": "3",
            },
        )
    with subject_context(user.subject_id):
        assert Observation.objects.get(day=today, concept_id="kindly:sleepdiary.efficiency").value == 81
    page = app_page(client, "selfcare:sleep", "/api/v1/selfcare/sleep")
    assert '"efficiency": 81' in page and "Jeden Tag zur selben Zeit aufstehen" in page
    own = str(client.get("/api/v1/health/own").json())
    assert "sleepdiary" not in own  # the diary has its own page


def test_packages_by_area_of_life_and_the_guided_start(make_user):
    _user, client = _client(make_user, "gus@example.com", ["diary", "visit"])
    page = modules_page(client)
    assert page["tab"] == "packages" and {"Herz und Stoffwechsel", "Lebensphasen"} <= {
        g["name"] for g in page["groups"]
    }
    assert modules_page(client, "?tab=modules")["tab"] == "modules"  # single modules in their own tab
    asked = modules_page(client, "?concern=sleep&concern=pressure&age=middle")
    part = " ".join(p["name"] for p in asked["suggested"])
    assert asked["asked"] and asked["chosen"] == ["sleep", "pressure"] and asked["age"] == "middle"
    assert "Besser schlafen" in part and "Blutdruck im Blick" in part and "Vorsorge" in part  # no diseases (ADR-0106)
    assert modules_page(client, "?age=")["asked"] and modules_page(client, "?age=")["suggested"] == []
    client.post(reverse("modules:index"), {"action": "package", "package": "men"})
    from accounts.models import User
    from modules.service import active

    assert {"men", "checkups"} <= set(active(User.objects.get(email="gus@example.com")))


def test_ready_made_experiments_by_goal_and_the_new_topics(make_user):
    _user, client = _client(make_user, "hal@example.com", ["bloodpressure", "sleepcare", "goals", "sleep"])
    goals = client.get("/api/v1/goals/experiments").json()["preset_goals"]
    titles = [g["title"] for g in goals]
    assert titles.index("Besser schlafen") < titles.index("Blutdruck")
    assert sum(any(p["key"] == "no_alcohol" for p in g["presets"]) for g in goals) >= 2  # one, several goals
    choice = app_page(client, "themes", "/api/v1/home/topics")
    assert reverse("selfcare:pressure") in choice and reverse("selfcare:sleep") in choice
    entry = app_page(client, "entry", "/api/v1/home/entry")
    assert reverse("selfcare:pressure") in entry and "?open=vitals" not in entry


def test_the_month_may_is_not_a_permission():
    """The label "May" of a share's permissions had overwritten the month
    name: dates in May read "Darf 2028"."""
    from django.template import Context, Template
    from django.utils import translation

    with translation.override("de"):
        assert Template('{{ d|date:"F Y" }}').render(Context({"d": date(2028, 5, 19)})) == "Mai 2028"
