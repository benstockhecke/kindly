"""
The diary (ADR-0041): moments with sliders that count only when touched,
feelings and context, the look back on the day (one per day), encrypted
notes that are never shared, the topics, the start page widget.
All values synthetic.
"""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, diary_day, diary_page, login, modules_page, start_page, switch_on
from core import notes
from core.rls import subject_context
from health.models import Observation
from sharing.models import DataTypeDomain
from sources.models import RawRecord
from test_sharing import signed_in

pytestmark = pytest.mark.django_db
MIND = ["kindly:mind.mood", "kindly:mind.energy", "kindly:mind.day", "kindly:mind.rested"]


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def client(alice, client):
    login(client, "alice@example.com")
    return client


def values(alice) -> dict:
    with subject_context(alice.subject_id):
        return {o.concept_id: o.value for o in Observation.objects.filter(concept_id__in=MIND)}


def records(alice, **filters):
    with subject_context(alice.subject_id):
        return list(RawRecord.objects.filter(source="kindly", **filters))


def test_only_touched_sliders_count(client, alice):
    client.post(
        reverse("mind:moment"),
        {"general.mood": "63", "general.mood_set": "1", "general.energy": "50", "general.energy_set": ""},
    )
    assert values(alice) == {"kindly:mind.mood": 63.0}
    # nothing touched, nothing written: no entry
    response = client.post(reverse("mind:moment"), {"general.mood": "50", "general.energy": "50"}, follow=True)
    assert "Regler" in response.content.decode()
    assert len(records(alice, data_type="mind_general")) == 1


def test_feelings_context_and_an_encrypted_note(client, alice):
    client.post(
        reverse("mind:moment"),
        {"emotions": ["calm", "grateful", "made-up"], "context": ["outdoors"], "note": "Synthetic walk by the lake"},
    )
    [entry] = records(alice, data_type="mind_general")
    assert entry.payload["emotions"] == ["calm", "grateful"] and entry.payload["context"] == ["outdoors"]
    [note] = records(alice, data_type="mind_note")
    assert "lake" not in str(note.payload)  # never in plain text in the database
    assert (
        notes.decrypt(note.payload, subject_id=alice.subject_id, ref=note.source_key)["note"]
        == "Synthetic walk by the lake"
    )
    with pytest.raises(Exception):  # bound to the person and the entry
        notes.decrypt(note.payload, subject_id=alice.subject_id, ref="note-other")
    page = diary_page(client)
    assert "Synthetic walk by the lake" in page and "ruhig" in page and "draußen" in page


def test_notes_are_never_shared_wellbeing_is_an_area(client):
    assert not DataTypeDomain.objects.filter(source="kindly", data_type="mind_note").exists()
    assert set(
        DataTypeDomain.objects.filter(source="kindly", data_type="mind_general").values_list("domain", flat=True)
    ) == {"mind"}


def test_one_look_back_per_day_saving_again_replaces_it(client, alice):
    today = timezone.localdate().isoformat()
    client.post(
        reverse("mind:review"),
        {
            "day": today,
            "general.day": "40",
            "general.day_set": "1",
            "general.good": "Synthetic phone call",
            "note": "first",
        },
    )
    client.post(
        reverse("mind:review"),
        {"day": today, "general.day": "70", "general.day_set": "1", "general.rested": "55", "general.rested_set": "1"},
    )
    assert values(alice) == {"kindly:mind.day": 70.0, "kindly:mind.rested": 55.0}
    assert len(records(alice, data_type="mind_general")) == 1
    assert records(alice, data_type="mind_note") == []  # the new look back has no text
    assert '"reviewed": true' in diary_page(client)  # the page says that saving again replaces it


def test_a_moment_can_be_added_later_and_deleted(client, alice):
    yesterday = timezone.localtime() - timedelta(days=1)
    client.post(
        reverse("mind:moment"),
        {"general.mood": "30", "general.mood_set": "1", "note": "later", "at": yesterday.strftime("%Y-%m-%dT%H:%M")},
    )
    with subject_context(alice.subject_id):
        assert Observation.objects.get(concept_id="kindly:mind.mood").day == yesterday.date()
    [entry] = records(alice, data_type="mind_general")
    assert client.post(reverse("mind:delete", args=["day-2026"])).status_code == 404  # never a pattern
    client.post(reverse("mind:delete", args=[entry.source_key]))
    assert records(alice) == [] and values(alice) == {}


def test_the_future_is_refused(client, alice):
    tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
    client.post(reverse("mind:review"), {"day": tomorrow, "general.day": "50", "general.day_set": "1"})
    assert records(alice) == []


def test_the_export_holds_the_notes_in_plain_text(client, alice):
    from accounts.data import export_user_data

    client.post(reverse("mind:moment"), {"note": "Synthetic export note"})
    with subject_context(alice.subject_id):
        exported = export_user_data(alice)
    assert exported["diary_notes"][0]["note"] == "Synthetic export note"


def test_menu_topics_help_and_widget(client, alice, settings):
    settings.KINDLY_CRISIS_HINTS = True  # the crisis hints, when switched on
    page = start_page(client)
    assert reverse("entry") in page  # "+ Enter" is always there (ADR-0059)
    assert reverse("mind:diary") in app_page(client, "entry", "/api/v1/home/entry")
    assert "0800 111 0 111" in client.get("/api/v1/mind/diary").json()["help"]  # always at the foot of the diary
    single = modules_page(client, "?tab=modules")
    assert single["consent_needed"] and single["consent_text"]  # the note about urges, to confirm with the skills
    client.post(reverse("home:add"), {"type": "checkin"})
    page = start_page(client)
    assert '"key": "general.mood"' in page  # the slider, drawn by the app
    response = client.post(reverse("mind:moment"), {"general.energy": "20", "general.energy_set": "1", "next": "home"})
    assert response.url == reverse("home")
    assert values(alice) == {"kindly:mind.energy": 20.0}


def test_professionals_have_no_diary(make_user, client):

    doc = make_user("doc@example.com", kind="professional")
    doc.save()
    client.logout()
    login(client, "doc@example.com")
    assert client.get(reverse("mind:diary")).status_code == 302


def test_the_calendar_and_a_day(client, alice):
    client.post(reverse("mind:moment"), {"general.mood": "64", "general.mood_set": "1", "note": "Synthetic day note"})
    today = timezone.localdate()
    page = app_page(client, "mind:history", "/api/v1/mind/month")
    assert f'"day": "{today.isoformat()}"' in page and '"mood": 64' in page and "✎" in page
    assert b'id="app"' in client.get(reverse("mind:day", args=[today.isoformat()])).content
    assert "Synthetic day note" in diary_day(client, today.isoformat())
    assert client.get("/api/v1/mind/day/not-a-day").status_code == 404
    future = (today + timedelta(days=1)).isoformat()
    assert client.get(reverse("mind:day", args=[future])).status_code == 404
    assert client.get(reverse("mind:day", args=["not-a-day"])).status_code == 404


def test_zero_urges_are_said_once_not_listed(client, alice):
    switch_on(client, "tension")
    client.post(
        reverse("mind:review"),
        {
            "day": timezone.localdate().isoformat(),
            "tension.urge_selfharm": "0",
            "tension.urge_suicide": "0",
            "general.day": "50",
            "general.day_set": "1",
        },
    )
    day = diary_day(client, timezone.localdate().isoformat())
    assert '"no_urges": true' in day and "Gedanken, nicht mehr leben zu wollen" not in day


def test_the_diary_over_the_api(client, alice, make_user):
    def send(method, path, body=None, who=client):
        return getattr(who, method)(f"/api/v1/mind{path}", body or {}, content_type="application/json")

    page = client.get("/api/v1/mind/diary").json()
    assert [s["key"] for s in page["moment_scales"]][:1] == ["general.mood"] and page["todays"] == []
    assert page["reviewed"] is False and page["skills"] is None and page["emotions"] and page["context"]
    refused = send("post", "/moment", {"ratings": {}}).json()  # no slider moved, nothing written
    assert refused["saved"] is False
    later = (timezone.localtime() + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")
    assert send("post", "/moment", {"ratings": {"general.mood": 60}, "at": later}).json()["saved"] is False
    body = {"ratings": {"general.mood": 60, "not.a.question": 5}, "emotions": ["calm"], "context": ["outdoors"]}
    assert send("post", "/moment", {**body, "note": "Synthetic API note"}).json()["saved"] is True
    assert values(alice) == {"kindly:mind.mood": 60.0}
    [entry] = client.get("/api/v1/mind/diary").json()["todays"]
    assert entry["note"] == "Synthetic API note" and entry["emotions"] == ["ruhig"] and entry["context"] == ["draußen"]
    assert entry["review"] is False and entry["time"] and entry["ratings"][0]["value"] == "60"
    # the look back: one per day, replaced by saving again, removed by saving nothing
    today = timezone.localdate().isoformat()
    assert send("put", "/review", {"day": today, "ratings": {"general.day": 70}}).json()["saved"] is True
    page = client.get("/api/v1/mind/diary").json()
    assert page["reviewed"] is True and [s["value"] for s in page["day_scales"] if s["key"] == "general.day"] == [70]
    assert send("put", "/review", {"day": today}).json()["saved"] is True  # nothing entered: said, and removed
    assert client.get("/api/v1/mind/diary").json()["reviewed"] is False
    tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
    assert send("put", "/review", {"day": tomorrow, "ratings": {"general.day": 70}}).json()["saved"] is False
    # the month, the day, the week
    month = client.get("/api/v1/mind/month").json()
    [day] = [d for week in month["weeks"] for d in week if d["today"]]
    assert day["mood"] == 60 and "✎" in day["marks"] and month["this_month"] and month["following"] is None
    assert client.get("/api/v1/mind/month?m=1999-13").json()["this_month"] is True  # no such month: this one
    assert client.get(f"/api/v1/mind/day/{tomorrow}").status_code == 404
    assert client.get(f"/api/v1/mind/day/{today}").json()["is_today"] is True
    week = client.get("/api/v1/mind/week").json()
    assert week["offset"] == 0 and week["moments"] == 1 and len(week["days"]) == 7
    assert client.get("/api/v1/mind/week?w=5").json()["offset"] == 0  # no week to come
    # nobody else's entry
    make_user("bob@example.com")
    bob = signed_in("bob@example.com")
    assert bob.get("/api/v1/mind/diary").json()["todays"] == []
    assert bob.delete(f"/api/v1/mind/entries/{entry['key']}").status_code == 404
    assert client.delete("/api/v1/mind/entries/not-a-key").status_code == 404
    assert client.delete(f"/api/v1/mind/entries/{entry['key']}").json()["saved"] is True
    assert client.get("/api/v1/mind/diary").json()["todays"] == []
