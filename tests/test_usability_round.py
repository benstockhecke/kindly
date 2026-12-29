"""
Round of usability fixes after Ben's tablet test (2026-12-04): the crisis
link only where it is likely to matter, switching a package off, the skills
kit built from experience, correcting nights without ticking boxes, a
usable choice of values for self-experiments. All values synthetic.
"""

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import modules_page, switch_on, topic_page
from core.rls import subject_context
from mind.models import MindSettings
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


# --- the crisis link in the header -------------------------------------------------------------


def _header(client) -> str:
    page = client.get(reverse("home")).content.decode()
    return page.split("</header>")[0]


def test_crisis_link_with_signs_of_crisis_modules(make_user, settings):
    settings.KINDLY_CRISIS_HINTS = True  # the crisis hints, when switched on
    make_user("alice@example.com")  # test modules: crisis and early warning signs on
    assert 'class="crisis-link"' in _header(signed_in("alice@example.com"))


def test_no_crisis_link_for_the_crisis_plan_alone(make_user, settings):
    settings.KINDLY_CRISIS_HINTS = True  # the crisis hints, when switched on
    alice = make_user("alice@example.com", modules=["diary", "visit", "crisis", "questionnaires"])
    client = signed_in("alice@example.com")
    assert 'class="crisis-link"' not in _header(client)
    client.post(reverse("mind:crisis"), {"signs": "Synthetic warning sign"})  # wrote a plan: then it belongs there
    with subject_context(alice.subject_id):
        assert MindSettings.objects.get().crisis
    assert 'class="crisis-link"' in _header(client)


# --- packages ----------------------------------------------------------------------------------


def test_switching_a_package_off_switches_off_its_own_modules(make_user):
    from modules.service import active

    alice = make_user("alice@example.com", modules=["diary", "visit", "pain", "meds"])
    alice.packages = ["pain"]  # kept under the pseudonym (ADR-0116)
    alice.save(update_fields=["packages"])
    client = signed_in("alice@example.com")
    cards = [p for g in modules_page(client)["groups"] for p in g["packages"]] + modules_page(client)["loose"]
    on = [p for p in cards if p["active"]]
    assert [p["key"] for p in on] == ["pain"] and on[0]["question"]  # asked before it goes off
    client.post(reverse("modules:index"), {"action": "package_off", "package": "pain"})
    alice.refresh_from_db()
    assert active(alice) == set()  # no other package holds them
    page = modules_page(client)
    assert not [p for g in page["groups"] for p in g["packages"] if p["active"]]


def test_package_states(make_user):
    """ADR-0070: switching a package off takes only the blocks none of the
    person's other packages holds."""
    from modules.service import package_removal

    on = {"diary", "visit", "emergency", "meds", "pain"}
    assert package_removal(on, "pain", {"start", "pain"}) == ["pain", "meds"]  # diary and report stay with "start"
    assert package_removal(on, "pain", {"pain"}) == ["diary", "pain", "meds", "visit"]


def test_the_support_package_replaces_the_carer_one():
    from modules.registry import PACKAGES

    assert "carer" not in PACKAGES and set(PACKAGES["support"].modules) == {"plan", "meds", "visit", "emergency"}


# --- the skills kit ----------------------------------------------------------------------------


def test_experience_counts_per_skill_and_suggests():
    from mind.skills import DEFAULT_LIMITS, experience, named, suggestions

    def entry(skills, helped, tension):
        return {"skills": skills, "helped": helped, "answers": [{"q": "tension.tension", "value": tension}]}

    seen = experience(
        [
            entry(["cold"], 2, 80),
            entry(["cold", "breathe"], 1, 75),
            entry(["breathe"], 0, 50),
            entry(["distract"], 0, 50),
            entry(["distract"], 0, 45),
            entry(["distract"], 0, 55),
        ],
        DEFAULT_LIMITS,
    )
    assert seen["cold"]["used"] == 2 and seen["cold"]["clearly"] == 1 and seen["cold"]["somewhat"] == 1
    assert seen["cold"]["score"] == 0.75 and seen["cold"]["zone"] == "high"
    mine = named(
        [
            {"key": "cold", "zone": "high"},
            {"key": "breathe", "zone": "mid"},
            {"key": "distract", "zone": "mid", "kit": True},
        ]
    )
    put_in, rarely = suggestions(mine, seen)
    assert [s["key"] for s in put_in] == ["cold"]  # helped twice
    assert [s["key"] for s in rarely] == ["distract"]  # in the kit, did not help three times


def test_the_skills_kit_page(make_user):
    alice = make_user("alice@example.com", modules=["diary", "skills"])
    client = signed_in("alice@example.com")
    switch_on(client, "tension")
    for helped in ("2", "1"):
        client.post(
            reverse("mind:moment"),
            {"tension.tension": "80", "tension.tension_set": "1", "skills": ["cold"], "helped": helped},
        )
    kit = client.get("/api/v1/mind/skills").json()
    assert [s["key"] for s in kit["put_in"]] == ["cold"] and "2-mal genutzt" in kit["put_in"][0]["seen"]
    client.post(reverse("mind:skills"), {"action": "kit_in", "key": "cold"})
    with subject_context(alice.subject_id):
        kit = [s for s in MindSettings.objects.get().skills if s.get("kit")]
    assert [s["key"] for s in kit] == ["cold"]
    kit = client.get("/api/v1/mind/skills").json()
    assert [s["key"] for z in kit["kit"] for s in z["skills"]] == ["cold"] and kit["put_in"] == []
    client.post(reverse("mind:skills"), {"action": "kit_out", "key": "cold"})
    with subject_context(alice.subject_id):
        assert not any(s.get("kit") for s in MindSettings.objects.get().skills)


# --- correcting nights -------------------------------------------------------------------------


def test_join_offered_only_for_the_entry_just_before():
    from health.views import KINDS, _join_offers

    t = timezone.make_aware(datetime(2026, 11, 30, 23, 0))

    def group(start_h, hours, records):
        start = t + timedelta(hours=start_h)
        return SimpleNamespace(start=start, end=start + timedelta(hours=hours), records=records, day=start.date())

    night_a, night_b, nap = group(0, 3, [1]), group(4, 3.5, [2]), group(24 + 14, 1, [3])
    groups = [nap, night_b, night_a]  # newest first, as on the page
    rows = [{} for _ in groups]
    _join_offers(KINDS["sleep"], groups, rows)
    assert rows[1]["join_with"]["records"] == [1]  # a night in two pieces, one hour apart
    assert "join_with" not in rows[0] and "join_with" not in rows[2]  # the nap is far from the night


# --- self-experiments --------------------------------------------------------------------------


def test_values_grouped_and_at_most_four(make_user):
    from goals.views import _choices

    concepts = [
        SimpleNamespace(code="loinc:93832-4", name="Schlafdauer", domains=["sleep"]),
        SimpleNamespace(code="kindly:x", name="Synthetic", domains=["stress"]),
    ]
    found = _choices(concepts)
    assert [c.code for c in found["common"]] == ["loinc:93832-4"]
    assert [[c.code for c in items] for _a, items in found["groups"]] == [
        ["kindly:x"],
        ["loinc:93832-4"],
    ]  # in the order of the areas

    make_user("alice@example.com")
    client = signed_in("alice@example.com")
    response = client.post(
        reverse("goals:experiments"),
        {
            "action": "experiment",
            "title": "Synthetic change",
            "days": "14",
            "outcome": ["loinc:93832-4", "loinc:40443-4", "loinc:41950-7", "loinc:29463-7", "kindly:mind.mood"],
        },
        follow=True,
    )
    from goals.models import Experiment

    alice = __import__("accounts.models", fromlist=["User"]).User.objects.get(email="alice@example.com")
    with subject_context(alice.subject_id):
        assert not Experiment.objects.exists()
    assert "höchstens vier" in response.content.decode()


def test_nights_show_two_weeks_first(make_user):
    from conftest import db_role
    from health.mapping import map_pending
    from sources.models import RawRecord
    from sources.sync import payload_hash

    alice = make_user("alice@example.com")
    now = timezone.now()
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        for i in range(20):
            day = timezone.localdate() - timedelta(days=i)
            onset = timezone.make_aware(datetime.combine(day - timedelta(days=1), datetime.min.time())) + timedelta(
                hours=23
            )
            payload = {
                "calendarDate": day.isoformat(),
                "sleepTimeSeconds": 7 * 3600,
                "sleepStartTimestampGMT": int(onset.timestamp() * 1000),
                "sleepEndTimestampGMT": int((onset + timedelta(hours=7)).timestamp() * 1000),
            }
            RawRecord.objects.create(
                subject_id=alice.subject_id,
                source="garmin",
                external_account_id="synthetic",
                data_type="sleep",
                source_key=f"sleep-{i}",
                payload=payload,
                payload_sha256=payload_hash(payload),
                occurred_at=now,
                first_seen_at=now,
                last_seen_at=now,
            )
        map_pending(RawRecord.objects.filter(subject_id=alice.subject_id))
    client = signed_in("alice@example.com")
    # the last two weeks first, more on request (the app's page asks the API; ADR-0162)
    first = client.get("/api/v1/health/nights").json()
    assert len(first["nights"]) == 14 and first["total"] == 20
    assert len(client.get("/api/v1/health/nights?limit=44").json()["nights"]) == 20
    assert len(client.get("/api/v1/health/nights?limit=1").json()["nights"]) == 14


def test_the_skills_kit_is_part_of_the_crisis_plan(make_user):
    make_user("alice@example.com", modules=["diary", "skills", "crisis"])
    client = signed_in("alice@example.com")
    switch_on(client, "tension")
    assert client.get("/api/v1/mind/crisis").json()["kit"] == []  # the page says: the kit is still empty
    client.post(reverse("mind:skills"), {"action": "kit_in", "key": "cold"})
    [skill] = client.get("/api/v1/mind/crisis").json()["kit"]
    assert skill["name"] and skill["zone"]  # what helps at high tension first
    make_user("bob@example.com", modules=["diary", "crisis"])
    assert signed_in("bob@example.com").get("/api/v1/mind/crisis").json()["kit"] is None  # no skills: no kit


def test_many_topics_get_a_switch_instead_of_a_row_of_tabs(make_user):
    """request, 2026-12-07: too many tabs under "My topics"."""
    make_user("tom@example.com", modules=None)
    client = signed_in("tom@example.com")
    for package in ("depression", "tension", "stress", "pain", "sleepcare", "weight"):
        client.post(reverse("modules:index"), {"action": "package", "package": package, "consent": "on"})
    page = client.get("/topics/depression/").content.decode()
    assert 'class="topic-switch"' in page and 'class="hub-tabs"' not in page and 'aria-current="page"' in page


def test_a_topic_page_asks_how_one_is_and_shows_what_was_done(make_user):
    """request, 2026-12-07: when a topic is on one's mind: how am I now, where do I stand, what did I do, what helps."""
    make_user("uma@example.com", modules=None)
    client = signed_in("uma@example.com")
    client.post(reverse("modules:index"), {"action": "package", "package": "depression"})
    topic = client.get("/api/v1/home/topics/depression").json()
    assert topic["checkin"] and topic["checkin"][0]["key"] == "general.mood"  # how are you right now
    assert all(not t["href"].startswith(reverse("questionnaires:index")) for t in topic["tools"])
    assert client.get("/api/v1/home/topics/nothing").status_code == 404
    assert client.get("/api/v1/home/topics/fitness").status_code == 404  # not one of hers
    answer = client.post(
        reverse("mind:moment"), {"general.mood": "40", "general.mood_set": "1", "next": "/topics/depression/"}
    )
    assert answer.url == "/topics/depression/"
    assert "Stimmung 40" in topic_page(client, "depression")
    assert client.post(
        reverse("mind:moment"), {"general.mood": "40", "general.mood_set": "1", "next": "//evil.example/topics/"}
    ).url == reverse("mind:diary")
