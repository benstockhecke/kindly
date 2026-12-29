"""
Menopause (ADR-0062): finer hot-flush entries with possible triggers, the
last bleeding as a fact, the person's own comparisons, ready-made
self-experiments, the report for the gynaecologist, heart and bones,
monthly reminders, the package. All values synthetic.
"""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import db_role, report_page, women_page
from core.rls import subject_context
from health.models import Episode, Observation
from reminders.models import Reminder
from test_sharing import signed_in

pytestmark = pytest.mark.django_db

MENOPAUSE = ["diary", "visit", "menopause", "questionnaires", "goals", "meds", "lab", "training", "sleep"]


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com", modules=MENOPAUSE)


@pytest.fixture
def client(alice):
    alice.womens_health = True
    alice.save(update_fields=["womens_health"])
    return signed_in("alice@example.com")


def _day(client, day, **values):
    data = {"day": day.isoformat(), **{k: str(v) for k, v in values.items() if k != "trigger"}}
    if "trigger" in values:
        data["trigger"] = values["trigger"]
    return client.post(reverse("women:menopause"), data)


def test_hot_flush_details_and_triggers(client, alice):
    today = timezone.localdate()
    _day(
        client,
        today,
        hot_flushes=6,
        hot_flush_severity=3,
        hot_flush_bother=2,
        night_sweats=1,
        trigger=["coffee", "alcohol", "nonsense"],
    )
    with subject_context(alice.subject_id):
        found = dict(Observation.objects.filter(day=today).values_list("concept_id", "value"))
    assert found["kindly:women.hot_flush_severity"] == 3 and found["kindly:women.hot_flush_bother"] == 2
    page = women_page(client, "menopause")
    assert '"hot_flush_severity": 3' in page and '"triggers": ["coffee", "alcohol"]' in page


def test_last_bleeding_is_a_fact_and_the_hint_general(client, alice):
    today = timezone.localdate()
    _day(client, today - timedelta(days=400), bleeding=1)
    page = women_page(client, "menopause")
    assert "Letzte Blutung" in page and "vor 13 Monaten" in page  # a fact; the general hint is the app's


def test_days_with_and_without_a_trigger(client, alice):
    today = timezone.localdate()
    for i in range(12):
        coffee = i % 2 == 0
        _day(
            client,
            today - timedelta(days=i),
            hot_flushes=8 if coffee else 3,
            **({"trigger": ["coffee"]} if coffee else {}),
        )
    from women.menopause import triggers

    with subject_context(alice.subject_id):
        found = triggers(alice.subject_id, today)
    assert [(t["key"], t["with"], t["without"]) for t in found] == [("coffee", 8, 3)]  # alcohol: no days with it
    assert [
        t["label"] for t in client.get("/api/v1/women?page=menopause&tab=insight").json()["insight"]["trigger_days"]
    ] == ["Kaffee"]


def test_a_ready_made_self_experiment(client, alice):
    form = client.get("/api/v1/goals/experiments?preset=no_alcohol").json()
    assert form["preset"]["title"] == "Kein Alkohol am Abend"
    assert "kindly:women.hot_flushes" in form["ticked"]
    assert form["choices"]["common"][0]["code"] in form["ticked"]  # the preset's values come first
    start = timezone.localdate() + timedelta(days=14)  # no entries yet: two weeks to have days to compare with
    assert form["start"] == start.isoformat() and form["missing"]
    _day(client, timezone.localdate(), hot_flushes=4, night_sweats=1, hot_flush_bother=1)
    form = client.get("/api/v1/goals/experiments?preset=no_spicy").json()
    assert form["start"] == timezone.localdate().isoformat() and form["missing"] == ""
    assert "?preset=no_alcohol" in women_page(client, "menopause", tab="insight")


def test_presets_only_with_their_module(make_user):
    make_user("bob@example.com", modules=["diary", "goals"])
    form = signed_in("bob@example.com").get("/api/v1/goals/experiments?preset=no_alcohol").json()
    assert form["preset"] is None and form["ticked"] == []
    assert all(p["key"] != "no_alcohol" for g in form["preset_goals"] for p in g["presets"])


def test_the_report_has_a_menopause_part_and_questions_to_take_over(client, alice):
    today = timezone.localdate()
    for i in range(5):
        _day(
            client,
            today - timedelta(days=i),
            hot_flushes=4 + i,
            hot_flush_severity=3 if i < 2 else 2,
            night_sweats=i % 2,
        )
    page = report_page(client)
    assert "Hitzewallungen: 6.0 pro Tag" in page or "Hitzewallungen: 6,0 pro Tag" in page
    assert "Stark an 2 von 5 Tagen" in page and '{"key": "hormones", "text": ' in page  # to take over
    client.post(reverse("visit:report"), {"add": "hormones", "days": "30"})
    page = report_page(client)
    assert (
        "in meinem Fall für oder gegen eine Hormontherapie"
        in page.split('class="report-questions"')[1].split("</p>")[0]
    )
    assert '{"key": "hormones"' not in page and '"suggestions": [{' in page  # taken over: no longer offered


def test_no_menopause_part_without_the_module(make_user):
    make_user("bob@example.com", modules=["diary", "visit"])
    page = report_page(signed_in("bob@example.com"))
    assert '"suggestions": []' in page


def test_monthly_reminders_from_the_page(client, alice):
    response = client.post(
        reverse("questionnaires:index"), {"key": "phq9", "every": "30", "next": reverse("women:menopause")}
    )
    assert response.url == reverse("women:menopause")
    with subject_context(alice.subject_id):
        assert Reminder.objects.get(kind="questionnaire").ref == "phq9:30"
    reminders = client.get("/api/v1/women?page=menopause&tab=body").json()["body"]["reminders"]
    assert {r["key"]: r["on"] for r in reminders} == {"mrs": False, "phq9": True}


def test_heart_and_bones_and_since_a_medication(client, alice):
    from sources.models import RawRecord
    from sources.sync import payload_hash
    from women.menopause import heart_and_bones, since_medication

    today = timezone.localdate()
    berlin = ZoneInfo("Europe/Berlin")
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        raw = RawRecord.objects.create(
            subject_id=alice.subject_id,
            source="garmin",
            external_account_id="acc",
            data_type="activity",
            source_key="a",
            payload={},
            payload_sha256=payload_hash({}),
            occurred_at=timezone.now(),
            first_seen_at=timezone.now(),
            last_seen_at=timezone.now(),
        )
        common = {
            "subject_id": alice.subject_id,
            "raw_record": raw,
            "source": "garmin",
            "mapper": "test@1",
            "provenance": "device",
            "tz": "Europe/Berlin",
        }
        for i, activity in enumerate(["strength_training"] * 8 + ["running"] * 4):
            day = today - timedelta(days=2 * i)
            Episode.objects.create(
                **common,
                kind_id="kindly:episode.training",
                day=day,
                detail={"activity": activity},
                start=datetime.combine(day, time(18), berlin),
                end=datetime.combine(day, time(19), berlin),
            )
        for code, value in (("loinc:8480-6", 128), ("loinc:8462-4", 82), ("loinc:13457-7", 142)):
            Observation.objects.create(**common, concept_id=code, day=today, value=value, original_value=value)
    client.post(
        reverse("meds:index"),
        {
            "action": "add",
            "name": "Synthetic hormone",
            "strength": "1 mg",
            "form": "tablet",
            "time": ["08:00"],
            "start": (today - timedelta(days=20)).isoformat(),
        },
    )
    for i in range(48):
        day = today - timedelta(days=i)
        _day(client, day, hot_flushes=(3 if i < 20 else 9) + i % 2, night_sweats=1 if i < 20 else 3)
    with subject_context(alice.subject_id):
        body = heart_and_bones(alice.subject_id, today)
        meds = since_medication(alice.subject_id, today)
    assert body["strength"] == 2.0  # 8 strength days in four weeks
    assert body["pressure"]["systolic"] == 128 and body["lab"][0]["value"] == 142
    assert meds[0]["name"] == "Synthetic hormone 1 mg" and meds[0]["rows"][0]["verdict"] == "clear"
    page = women_page(client, "menopause", tab="body")
    assert "Krafttraining: 2 Tage pro Woche" in page and "Blutdruck: 128/" in page and "142" in page
    insight = client.get("/api/v1/women?page=menopause&tab=insight").json()["insight"]
    assert insight["since_meds"][0]["title"].startswith("Seit Synthetic hormone 1 mg")
    assert insight["since_meds"][0]["rows"][0]["clear"] is True


def test_the_menopause_package():
    from modules.registry import PACKAGES

    assert {"menopause", "questionnaires", "goals", "visit"} <= set(PACKAGES["menopause"].modules)


def test_the_menopause_page_puts_the_entry_first(client, alice):
    from women.models import WomenSettings  # noqa: F401

    client.post(reverse("women:menopause"), {"action": "settings", "phase": "menopause"})
    today_tab = client.get("/api/v1/women?page=menopause").json()
    assert [t["key"] for t in today_tab["tabs"]] == ["today", "insight", "body"] and today_tab["tab"] == "today"
    assert today_tab["insight"] is None and today_tab["body"] is None  # in their own tabs
    insight = client.get("/api/v1/women?page=menopause&tab=insight").json()
    assert insight["tab"] == "insight" and insight["insight"] is not None and insight["calendar"] is not None
    assert client.get("/api/v1/women?page=menopause&tab=nothing").json()["tab"] == "today"


def test_one_package_per_life_situation():
    from modules.registry import PACKAGES

    women = PACKAGES["women"]
    assert "menopause" not in women.modules and str(women.name) == "Zyklus und Schwangerschaft"
    assert [k for k, p in PACKAGES.items() if "menopause" in p.modules] == ["menopause"]


def test_menopause_is_a_page_of_its_own_with_its_complaints(make_user):
    """ADR-0067: the topic "Menopause" showed the cycle (the phase was
    set to cycle); sleep problems were missing; basal temperature has no place
    in the menopause."""
    make_user("bob@example.com", modules=["cycle", "menopause", "visit"])
    from accounts.models import User

    bob = User.objects.get(email="bob@example.com")  # kept under the pseudonym (ADR-0116)
    bob.womens_health = True
    bob.save(update_fields=["womens_health"])
    client = signed_in("bob@example.com")
    cycle_page = client.get("/api/v1/women").json()
    assert cycle_page["phase"] != "menopause" and cycle_page["tabs"] == []
    page = client.get("/api/v1/women?page=menopause").json()
    assert page["phase"] == "menopause" and page["cycle"] is None and page["tabs"]
    symptoms = {s["key"]: s["label"] for s in page["symptoms"]}
    assert symptoms["sleep"] == "Schlafstörungen" and "breasts" not in symptoms
    today = timezone.localdate()
    client.post(
        reverse("women:menopause"),
        {"day": today.isoformat(), "hot_flushes": "3", "symptom": ["sleep", "joints", "nonsense"]},
    )
    assert client.get("/api/v1/women?page=menopause").json()["entry"]["symptoms"] == ["sleep", "joints"]
    report = report_page(client)
    assert "Schlafstörungen (1)" in report
