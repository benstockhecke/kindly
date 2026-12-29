"""
Topics of the diary (ADR-0042): switching on with consent, tension and
skills, urges as an area of their own, help after strong urges, the crisis
plan (encrypted), activities, the weekly card for the person and for a
therapist. All values synthetic.
"""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from core.rls import subject_context
from health.models import Observation
from mind.models import MindSettings
from sharing.context import claim_shares
from sharing.models import DataTypeDomain
from sources.models import RawRecord
from test_sharing import share, signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


from conftest import app_page, diary_page, switch_on  # noqa: E402


def values(alice, *codes) -> dict:
    with subject_context(alice.subject_id):
        return {o.concept_id: o.value for o in Observation.objects.filter(concept_id__in=codes)}


def test_the_tension_topic_needs_a_confirmation(client, alice):
    assert "bestätige" in switch_on(client, "tension", consent=False).content.decode()
    switch_on(client, "tension")
    with subject_context(alice.subject_id):
        assert MindSettings.objects.get().topics == ["tension"]
    page = diary_page(client)
    assert '"key": "tension.tension"' in page and '"key": "tension.urge_selfharm"' in page and "Kälte" in page


def test_tension_and_skills_and_the_own_skills_at_high_tension(client, alice):
    switch_on(client, "tension")
    response = client.post(
        reverse("mind:moment"),
        {"tension.tension": "85", "tension.tension_set": "1", "skills": ["cold", "breathe", "not-mine"], "helped": "1"},
        follow=True,
    )
    assert "hohe Anspannung" in response.content.decode() and "Kälte" in response.content.decode()
    assert values(alice, "kindly:mind.tension", "kindly:mind.skills_used", "kindly:mind.skill_help") == {
        "kindly:mind.tension": 85.0,
        "kindly:mind.skills_used": 2.0,
        "kindly:mind.skill_help": 50.0,
    }


def test_urges_are_an_area_of_their_own_and_strong_urges_show_help(client, alice, settings):
    settings.KINDLY_CRISIS_HINTS = True  # the crisis hints, when switched on
    switch_on(client, "tension")
    response = client.post(
        reverse("mind:review"),
        {
            "day": timezone.localdate().isoformat(),
            "tension.urge_selfharm": "4",
            "tension.selfharm": "0",
            "tension.tension_max": "60",
            "tension.tension_max_set": "1",
        },
        follow=True,
    )
    assert "0800 111 0 111" in response.content.decode()  # a calm pointer to help, nothing else happens
    with subject_context(alice.subject_id):
        assert set(RawRecord.objects.filter(source="kindly").values_list("data_type", flat=True)) == {
            "mind_general",
            "mind_tension",
            "mind_urges",
        }
    assert values(alice, "kindly:mind.urge_selfharm", "kindly:mind.selfharm") == {
        "kindly:mind.urge_selfharm": 4.0,
        "kindly:mind.selfharm": 0.0,
    }
    assert set(
        DataTypeDomain.objects.filter(source="kindly", data_type="mind_urges").values_list("domain", flat=True)
    ) == {"mind_urges"}


def test_without_the_topic_its_questions_are_ignored(client, alice):
    client.post(
        reverse("mind:moment"),
        {"tension.tension": "85", "tension.tension_set": "1", "general.mood": "40", "general.mood_set": "1"},
    )
    assert values(alice, "kindly:mind.tension", "kindly:mind.mood") == {"kindly:mind.mood": 40.0}


def test_own_skills_and_limits(client, alice):
    switch_on(client, "tension")
    client.post(reverse("mind:skills"), {"action": "add", "name": "Synthetic loud music", "zone": "high"})
    client.post(reverse("mind:skills"), {"action": "remove", "key": "cold"})
    client.post(reverse("mind:skills"), {"action": "limits", "mid": "30", "high": "60"})
    client.post(reverse("mind:skills"), {"action": "limits", "mid": "80", "high": "60"})  # refused
    with subject_context(alice.subject_id):
        stored = MindSettings.objects.get()
    assert stored.zones == {"mid": 30, "high": 60}
    assert "cold" not in {s["key"] for s in stored.skills}
    assert "Synthetic loud music" in app_page(client, "mind:skills", "/api/v1/mind/skills")


def test_the_crisis_plan_is_encrypted(client, alice):
    client.post(reverse("mind:crisis"), {"signs": "Synthetic sign", "people": "Synthetic friend 0123"})
    with subject_context(alice.subject_id):
        assert "Synthetic" not in str(MindSettings.objects.get().crisis)
    page = app_page(client, "mind:crisis", "/api/v1/mind/crisis")
    assert "Synthetic friend 0123" in page and '"filled": true' in page  # the numbers to call are the app's own


def test_activities_planned_done_and_rated(client, alice):
    switch_on(client, "activation")
    today = timezone.localdate()
    client.post(
        reverse("mind:activities"),
        {"action": "plan", "title": "Synthetic walk", "day": today.isoformat(), "area": "health"},
    )
    client.post(reverse("mind:activities"), {"action": "plan", "title": "Synthetic call", "day": today.isoformat()})
    with subject_context(alice.subject_id):
        first, second = RawRecord.objects.filter(data_type="mind_activation").order_by("pk")
    assert "Synthetic" not in str(first.payload)  # the title is free text: encrypted
    client.post(
        reverse("mind:activities"), {"action": "done", "key": first.source_key, "pleasure": "7", "mastery": "4"}
    )
    client.post(reverse("mind:activities"), {"action": "skipped", "key": second.source_key})
    daily = values(alice, "kindly:mind.activities_done", "kindly:mind.pleasure", "kindly:mind.mastery")
    assert daily == {"kindly:mind.activities_done": 1.0, "kindly:mind.pleasure": 7.0, "kindly:mind.mastery": 4.0}
    page = app_page(client, "mind:activities", "/api/v1/mind/activities")
    assert "Synthetic walk" in page


def test_the_weekly_card_for_the_person_and_a_therapist(client, alice, make_user):
    switch_on(client, "tension")
    now = timezone.localtime().replace(tzinfo=None, second=0, microsecond=0)
    for minutes, mood in ((0, 40), (1, 70), (2, 50)):  # minutes apart: never across midnight or a new week
        at = (now - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M")
        client.post(reverse("mind:moment"), {"general.mood": str(mood), "general.mood_set": "1", "at": at})
    client.post(reverse("mind:review"), {"day": timezone.localdate().isoformat(), "tension.urge_selfharm": "2"})
    page = app_page(client, "mind:week", "/api/v1/mind/week")
    assert "Stimmung (Mittel)" in page and "Drang, mir selbst zu schaden" in page
    assert '"instability": null' not in page  # the swings between entries
    # a therapist with "wellbeing" sees the card without the urges
    doc_account = make_user("doc@example.com", kind="professional")  # only professionals take shares (ADR-0153)
    doc_account.review = "approved"
    doc_account.save()
    share(client, "doc@example.com", ["mind"], role="therapist")
    doc = get_user("doc@example.com")
    claim_shares(doc)
    reader = signed_in("doc@example.com")
    [s] = reader.get(reverse("care:index")).context["shares"]
    seen = reader.get(reverse("care:person", args=[s.pk])).content.decode()
    assert "Stimmung (Mittel)" in seen and "Drang, mir selbst zu schaden" not in seen


def get_user(email):
    from django.contrib.auth import get_user_model

    return get_user_model().objects.get(email=email)


def test_the_new_pages_answer(client):
    for name in ("mind:crisis", "mind:week"):
        assert client.get(reverse(name)).status_code == 200, name
    for name in ("mind:breathe", "mind:skills", "mind:activities"):  # their modules are off (ADR-0058)
        assert client.get(reverse(name)).url.startswith(reverse("modules:index")), name
    switch_on(client, "tension")
    switch_on(client, "activation")
    for name in ("mind:breathe", "mind:skills", "mind:activities"):
        assert client.get(reverse(name)).status_code == 200, name


def test_skills_crisis_plan_and_activities_over_the_api(client, alice, make_user):
    def send(method, path, body=None, who=client):
        return getattr(who, method)(f"/api/v1/mind{path}", body or {}, content_type="application/json")

    switch_on(client, "tension")
    kit = client.get("/api/v1/mind/skills").json()
    assert (
        kit["kit"] == [] and len(kit["all"]) == 3 and kit["any_seen"] is False and (kit["mid"], kit["high"]) == (40, 70)
    )
    assert send("post", "/skills", {"name": "Synthetic loud music", "zone": "high"}).json()["saved"] is True
    send("post", "/skills", {"name": "Synthetic", "zone": "nowhere"})  # no such level: nothing
    high = client.get("/api/v1/mind/skills").json()["all"][0]["skills"]
    [own] = [s for s in high if s["name"] == "Synthetic loud music"]
    with subject_context(alice.subject_id):
        assert "Synthetic" not in str(MindSettings.objects.get().skills)  # an own skill's name is encrypted
    send("post", f"/skills/{own['key']}/kit_in")
    assert [s["key"] for z in client.get("/api/v1/mind/skills").json()["kit"] for s in z["skills"]] == [own["key"]]
    assert send("put", "/skills/limits", {"mid": 80, "high": 40}).json()["saved"] is False
    assert send("put", "/skills/limits", {"mid": 35, "high": 80}).json()["saved"] is True
    assert client.get("/api/v1/mind/skills").json()["mid"] == 35
    send("post", f"/skills/{own['key']}/remove")
    assert send("post", f"/skills/{own['key']}/explode").status_code == 422
    # the crisis plan: encrypted, only the person's
    plan = client.get("/api/v1/mind/crisis").json()
    assert plan["filled"] is False and plan["people"] == [] and len(plan["sections"]) == 7
    assert send("put", "/crisis", {"sections": {"signs": "Synthetic sign", "nothing": "x"}}).json()["saved"] is True
    plan = client.get("/api/v1/mind/crisis").json()
    assert plan["filled"] and {s["key"]: s["value"] for s in plan["sections"]}["signs"] == "Synthetic sign"
    make_user("bob@example.com")
    bob = signed_in("bob@example.com")
    assert bob.get("/api/v1/mind/crisis").json()["filled"] is False
    send("put", "/crisis", {"sections": {}})  # an empty plan is removed
    assert client.get("/api/v1/mind/crisis").json()["filled"] is False
    # activities
    switch_on(client, "activation")
    assert send("post", "/activities", {"title": " "}).json()["said"] == []  # nothing to plan
    assert send("post", "/activities", {"title": "Synthetic walk", "area": "joy"}).json()["saved"] is True
    [due] = client.get("/api/v1/mind/activities").json()["open"]
    assert due["title"] == "Synthetic walk" and "Freude" in due["when"]
    assert send("post", f"/activities/{due['key']}/done", {"pleasure": 7, "mastery": 40}).json()["saved"] is True
    [done] = client.get("/api/v1/mind/activities").json()["finished"]
    assert (done["pleasure"], done["mastery"], done["skipped"]) == (7, None, False)  # 0 to 10 only
    assert send("post", "/activities/not-a-key/done", {}).json()["said"] == []
