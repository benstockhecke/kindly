"""
Medication (ADR-0049): plan with reminders, intake from the medication page
and from "Today", as needed, side effects, sharing with an account. All
values synthetic.
"""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import meds_page, start_page
from core.rls import subject_context
from meds.models import Medication, MedicationEvent
from reminders.models import Reminder
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com", view_mode="simple")


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def _add(client, **extra):
    data = {
        "action": "add",
        "name": "Synthetamol",
        "strength": "50 mg",
        "dose": "1 tablet",
        "form": "tablet",
        "time": ["00:01", "23:58"],
        "reason": "Synthetic reason",
        "remind": "on",
    }
    data.update(extra)
    return client.post(reverse("meds:index"), data)


def test_a_medication_with_its_reminder(client, alice):
    _add(client)
    with subject_context(alice.subject_id):
        med = Medication.objects.get()
        reminder = Reminder.objects.get()
    assert "Synthetamol" not in str(med.box)  # encrypted
    assert reminder.kind == "medication" and reminder.ref == str(med.uid) and reminder.times == ["00:01", "23:58"]
    page = meds_page(client)
    assert "Synthetamol 50 mg" in page and "00:01" in page
    home = start_page(client)
    assert "Synthetamol 50 mg (1 tablet) einnehmen" in home and "due-dot" in home
    # ✓ in "Today": recorded as taken
    client.post(
        reverse("reminders:mark"),
        {"uid": str(reminder.uid), "day": timezone.localdate().isoformat(), "time": "00:01", "next": "/"},
    )
    with subject_context(alice.subject_id):
        assert MedicationEvent.objects.get().kind == "taken"
    assert "due-dot" not in start_page(client)
    assert (
        reverse("meds:index") in client.get(reverse("documents:index")).content.decode()
    )  # in the menu (request, 2026-12-07


def test_as_needed_side_effects_and_ending(client, alice):
    _add(client, name="Synthetic drops", time=[], as_needed="on")
    with subject_context(alice.subject_id):
        med = Medication.objects.get()
        assert not Reminder.objects.exists()  # no times, no reminder
    client.post(reverse("meds:index"), {"action": "needed", "uid": str(med.uid)})
    client.post(
        reverse("meds:index"), {"action": "effect", "uid": str(med.uid), "strength": "2", "text": "Synthetic dizziness"}
    )
    page = meds_page(client)
    assert "Synthetic dizziness" in page and "Einmal in den letzten 30 Tagen genommen." in page
    client.post(reverse("meds:index"), {"action": "stop", "uid": str(med.uid)})
    with subject_context(alice.subject_id):
        med.refresh_from_db()
    assert med.end == timezone.localdate()
    # request, 2026-12-17: "Nehme ich wieder": back in the current list
    resumed = client.post("/api/v1/meds/" + str(med.uid) + "/resume", {}, content_type="application/json").json()
    assert resumed["saved"] is True
    with subject_context(alice.subject_id):
        med.refresh_from_db()
    assert med.end is None
    assert [m["uid"] for m in client.get("/api/v1/meds").json()["current"]] == [str(med.uid)]


def test_a_medication_needs_times_or_as_needed(client, alice):
    _add(client, time=[])
    with subject_context(alice.subject_id):
        assert not Medication.objects.exists()


def test_adherence_counts_past_days():
    from meds.service import adherence

    class Med:  # only what adherence reads
        times = ["08:00"]
        start = None
        created_at = timezone.now() - timedelta(days=30)
        events = None

    assert adherence(Med(), days=0) is None


def test_shared_with_a_doctor_only_with_the_area(client, alice, make_user):
    from conftest import db_role
    from sharing.models import Share

    _add(client)
    doc = make_user("doc@example.com", kind="professional")  # only professionals take shares (ADR-0153)
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        without = Share.objects.create(
            subject_id=alice.subject_id,
            grantee_id=doc.subject_id,
            grantee_hmac="0" * 64,
            label="Synthetic",
            role="doctor",
            domains=["sleep"],
            consent_version="share-consent/1",
        )
    doc_client = signed_in("doc@example.com")
    assert (
        "Synthetamol" not in doc_client.get(reverse("care:person", args=[without.pk]) + "?tab=records").content.decode()
    )
    from sharing.context import viewing

    with subject_context(doc.subject_id), viewing(alice.subject_id):
        assert not Medication.objects.filter(subject_id=alice.subject_id).exists()  # the database agrees
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        Share.objects.filter(pk=without.pk).update(domains=["sleep", "medication"])
    page = doc_client.get(reverse("care:person", args=[without.pk]) + "?tab=records").content.decode()
    assert "Synthetamol 50 mg" in page and "Synthetic reason" in page


def test_supplements_have_a_page_of_their_own(client):
    """request, 2026-12-07: supplements apart from medications."""
    client.post(
        reverse("meds:supplements"),
        {
            "action": "add",
            "kind": "supplement",
            "name": "Synthetic D3",
            "strength": "1000 IU",
            "form": "capsule",
            "as_needed": "on",
        },
    )
    client.post(
        reverse("meds:index"),
        {
            "action": "add",
            "kind": "medication",
            "name": "Synthetamol",
            "strength": "5 mg",
            "form": "tablet",
            "as_needed": "on",
        },
    )
    meds = meds_page(client)
    supplements = meds_page(client, "supplement")
    assert "Synthetamol" in meds and "Synthetic D3" not in meds
    assert "Synthetic D3" in supplements and "Synthetamol" not in supplements
    # ADR-0167, E5: one place "Medications" with two tabs, under "More"
    assert reverse("meds:supplements") in meds.split('class="hub-tabs"')[1].split("</nav>")[0]
    assert reverse("meds:index") in meds.split('class="main-more-body"')[1].split("</details>")[0]


def test_medications_over_the_api(client, alice, make_user):
    def send(method, path, body=None, who=client):
        return getattr(who, method)(f"/api/v1/meds{path}", body or {}, content_type="application/json")

    refused = send("post", "", {"name": "Synthetamol"}).json()  # no times and not "when needed"
    assert refused["saved"] is False and refused["uid"] is None and refused["said"][0]["level"] == "error"
    assert refused["said"][0]["field"] == "times"  # request, 2026-12-13: the page marks the field that is wrong
    nameless = send("post", "", {"name": "", "as_needed": True}).json()
    assert nameless["saved"] is False and nameless["said"][0]["field"] == "name"
    late = {"name": "Synthetamol", "as_needed": True, "start": "2026-12-10", "end": "2026-12-01"}
    assert send("post", "", late).json()["said"][0]["field"] == "end"
    saved = send(
        "post", "", {"name": "Synthetamol", "strength": "50 mg", "dose": "1", "times": ["08:00", "20:00"]}
    ).json()
    assert saved["saved"] is True and saved["said"][0]["text"] == "Gespeichert."
    uid = saved["uid"]
    page = client.get("/api/v1/meds").json()
    [card] = page["current"]
    assert card["label"] == "Synthetamol 50 mg" and card["line"] == "1 · 08:00, 20:00" and card["unreminded"] is True
    assert [(p["slot"], p["state"]) for p in page["plan"]] == [("08:00", "open"), ("20:00", "open")]
    assert client.get("/api/v1/meds?only=supplement").json()["current"] == []
    assert client.get("/api/v1/meds?only=tea").status_code == 422
    send("post", f"/{uid}/taken", {"slot": "08:00"})
    send("post", f"/{uid}/skipped", {"slot": "20:00"})
    send("post", f"/{uid}/taken", {"slot": "12:00"})  # not one of its times: nothing
    assert [p["state"] for p in client.get("/api/v1/meds").json()["plan"]] == ["taken", "skipped"]
    send("post", f"/{uid}/effect", {"strength": "3", "text": "Synthetic dizziness"})
    [effect] = client.get("/api/v1/meds").json()["current"][0]["effects"]
    assert "Synthetic dizziness (stark)" in effect
    form = client.get(f"/api/v1/meds/{uid}").json()
    assert form["name"] == "Synthetamol" and form["times"] == ["08:00", "20:00"] and form["photo"] == ""
    changed = {"name": "Synthetamol", "as_needed": True, "kind": "supplement", "reason": "Synthetic reason"}
    assert send("put", f"/{uid}", changed).json()["uid"] == uid
    [moved] = client.get("/api/v1/meds?only=supplement").json()["current"]
    assert moved["as_needed"] and "bei Bedarf" in moved["line"] and moved["needed"]
    assert send("post", f"/{uid}/needed").json()["saved"] is True
    # nobody else's
    make_user("bob@example.com")
    bob = signed_in("bob@example.com")
    assert bob.get(f"/api/v1/meds/{uid}").status_code == 404
    assert send("put", f"/{uid}", changed, who=bob).status_code == 404
    assert send("post", f"/{uid}/delete", who=bob).status_code == 404
    assert bob.delete(f"/api/v1/meds/{uid}/photo").status_code == 404
    assert send("post", f"/{uid}/explode").status_code == 422
    send("post", f"/{uid}/stop")
    assert send("post", f"/{uid}/delete").json()["saved"] is True
    with subject_context(alice.subject_id):
        assert not Medication.objects.exists()


def test_an_answer_is_taken_back_and_past_days_are_entered(client, alice):
    """request, 2026-12-14: "versehentlich auf genommen geklickt … keine Option, das rückgängig zu machen", and intake
    for past days entered or removed: up to 30 days back, never ahead; its value goes with the answer."""
    from health.models import Observation

    def send(path, body=None):
        return client.post(f"/api/v1/meds{path}", body or {}, content_type="application/json").json()

    uid = send("", {"name": "Synthetamol", "times": ["08:00"]})["uid"]
    pain = send("", {"name": "Synthetic Schmerzmittel", "as_needed": True})["uid"]
    today = timezone.localdate()
    send(f"/{uid}/taken", {"slot": "08:00"})
    assert client.get("/api/v1/meds").json()["plan"][0]["state"] == "taken"
    with subject_context(alice.subject_id):
        assert Observation.objects.filter(concept_id="kindly:med.taken").count() == 1
    said = send(f"/{uid}/open", {"slot": "08:00"})
    assert said["said"][0]["text"] == "Zurückgenommen: Diese Einnahme ist wieder offen."
    assert client.get("/api/v1/meds").json()["plan"][0]["state"] == "open"
    with subject_context(alice.subject_id):
        assert Observation.objects.filter(concept_id="kindly:med.taken").count() == 0  # the value went with it

    three = str(today - timedelta(days=3))
    send(f"/{uid}/skipped", {"slot": "08:00", "day": three})
    page = client.get(f"/api/v1/meds?day={three}").json()
    assert page["day"] == three and page["first_day"] == str(today - timedelta(days=30))
    assert page["plan"][0]["state"] == "skipped"
    assert client.get("/api/v1/meds").json()["plan"][0]["state"] == "open"  # today untouched
    assert client.get(f"/api/v1/meds?day={today - timedelta(days=90)}").json()["day"] == page["first_day"]
    ahead = send(f"/{uid}/taken", {"slot": "08:00", "day": str(today + timedelta(days=1))})
    assert ahead["said"][0]["level"] == "error"

    send(f"/{pain}/needed", {"day": three})
    [entry] = client.get(f"/api/v1/meds?day={three}").json()["taken_as_needed"]
    assert entry["label"] == "Synthetic Schmerzmittel" and entry["time"] == ""  # entered afterwards: no time
    assert [m["label"] for m in page["as_needed"]] == ["Synthetic Schmerzmittel"]
    send(f"/{pain}/remove_needed", {"entry": entry["id"], "day": three})
    assert client.get(f"/api/v1/meds?day={three}").json()["taken_as_needed"] == []
    send(f"/{pain}/needed")
    [now] = client.get("/api/v1/meds").json()["taken_as_needed"]
    assert now["time"]  # today: with the time it was noted


def test_taken_unless_the_person_says_otherwise(client, alice, monkeypatch):
    """request, 2026-12-15: "immer genommen, solange ich nichts anderes sage": once a time has passed, kindly enters
    it as taken, marked assumed; the person says only when it was forgotten. Never before the day it was switched
    on, never a time still to come, never over an answer of the person."""
    from datetime import datetime

    from meds import service as S
    from meds.assumed import enter_passed

    def send(path, body=None, method="post"):
        return getattr(client, method)(f"/api/v1/meds{path}", body or {}, content_type="application/json").json()

    today = timezone.localdate()
    uid = send("", {"name": "Synthetamol", "times": ["00:01", "23:58"], "assume_taken": True})["uid"]
    form = client.get(f"/api/v1/meds/{uid}").json()
    assert form["assume_taken"] is True
    plan = client.get("/api/v1/meds").json()["plan"]
    assert [(p["slot"], p["state"], p["assumed"]) for p in plan] == [("00:01", "taken", True), ("23:58", "open", False)]
    [card] = client.get("/api/v1/meds").json()["current"]
    assert card["assume_taken"] and not card["unreminded"]

    # forgotten: the person's answer stays, the housekeeping never overwrites it
    send(f"/{uid}/skipped", {"slot": "00:01"})
    late = timezone.make_aware(datetime.combine(today, datetime.max.time().replace(microsecond=0)))
    assert enter_passed(late) == 1  # only 23:58, once its time has passed
    plan = client.get("/api/v1/meds").json()["plan"]
    assert [(p["state"], p["assumed"]) for p in plan] == [("skipped", False), ("taken", True)]
    assert enter_passed(late) == 0  # nothing twice
    # taken back: it counts as taken again
    said = send(f"/{uid}/open", {"slot": "00:01"})
    assert said["said"][0]["text"] == "Zurückgenommen: Diese Einnahme gilt wieder als genommen."
    assert client.get("/api/v1/meds").json()["plan"][0]["assumed"] is True
    # confirmed by the person: no longer assumed
    send(f"/{uid}/taken", {"slot": "00:01"})
    assert client.get("/api/v1/meds").json()["plan"][0] == {**plan[0], "state": "taken", "assumed": False}

    # never before the day it was switched on
    with subject_context(alice.subject_id):
        med = Medication.objects.get(uid=uid)
        med.assumed_from = today
        med.save()
        assert S.assume(med, late) == 0
        assert not MedicationEvent.objects.filter(medication=med, day=today - timedelta(days=1)).exists()
        # the raw record says it was assumed
        from sources.models import RawRecord

        payloads = [r.payload for r in RawRecord.objects.filter(subject_id=alice.subject_id, data_type="med_intake")]
        assert any(p.get("assumed") for p in payloads) and not all(p.get("assumed") for p in payloads)

    # switched off: nothing more is entered; when needed it cannot be switched on
    send(f"/{uid}", {"name": "Synthetamol", "times": ["00:01", "23:58"]}, method="put")
    with subject_context(alice.subject_id):
        assert Medication.objects.get(uid=uid).assumed_from is None
    pain = send("", {"name": "Synthetic Schmerzmittel", "as_needed": True, "assume_taken": True})["uid"]
    with subject_context(alice.subject_id):
        assert Medication.objects.get(uid=pain).assume_taken is False


def test_the_widget_medications_today(client, alice):
    """request, 2026-12-15: a widget to tick off what has to be taken, none taken when needed."""

    def send(path, body=None):
        return client.post(f"/api/v1/meds{path}", body or {}, content_type="application/json").json()

    alice.view_mode = "full"  # the simple view has a fixed start page
    alice.save()
    send("", {"name": "Synthetamol", "strength": "50 mg", "times": ["00:01"]})
    send("", {"name": "Synthetic Vitamin", "times": ["23:58"], "kind": "supplement"})
    send("", {"name": "Synthetic Schmerzmittel", "as_needed": True})
    client.post(reverse("home:add"), {"type": "meds_today"})
    widget = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "meds_today")
    assert widget["title"] == "Medikamente heute"
    lines = widget["body"]["lines"]
    assert [(line["label"], line["supplement"], line["state"], line["later"]) for line in lines] == [
        ("Synthetamol 50 mg", False, "open", False),
        ("Synthetic Vitamin", True, "open", True),
    ]
    assert widget["body"]["href"] == "/medications/"
