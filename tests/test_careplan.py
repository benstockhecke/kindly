"""
The plan (ADR-0051): own tasks, measuring and questionnaire tasks with
their reminders; suggestions of a professional decided by the person;
notes for the next session; "since the last look" and laboratory values over
time on the professional's side. All values synthetic.
"""

import pytest
from django.urls import reverse
from django.utils import timezone

from careplan.models import Task
from conftest import app_page, start_page
from core.rls import subject_context
from reminders.models import Reminder
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


@pytest.fixture
def doc(make_user):
    user = make_user("doc@example.com", kind="professional")
    user.profession, user.first_name, user.review = "doctor", "Dr. Synthetic", "approved"
    user.save()
    return user


def _share(alice, doc, items=("values", "suggest_plan"), domains=("lab", "mind")):
    from conftest import db_role
    from sharing.models import Share

    with db_role("kindly_owner"), subject_context(alice.subject_id):
        return Share.objects.create(
            subject_id=alice.subject_id,
            grantee_id=doc.subject_id,
            grantee_hmac="0" * 64,
            label="Synthetic",
            role="doctor",
            domains=list(domains),
            items=list(items),
            consent_version="share-consent/1",
        )


def test_own_tasks_with_reminders_and_ticking(client, alice):
    client.post(
        reverse("careplan:index"),
        {
            "action": "add",
            "kind": "homework",
            "title": "Synthetic skill practice",
            "time": ["18:00"],
            "weekday": ["0", "2", "4"],
        },
    )
    client.post(
        reverse("careplan:index"),
        {"action": "add", "kind": "measure", "concept": "loinc:8480-6", "time": ["08:00", "20:00"], "days": "14"},
    )
    with subject_context(alice.subject_id):
        homework = Task.objects.get(kind="homework")
        measure = Task.objects.get(kind="measure")
        reminders = {r.ref: r for r in Reminder.objects.all()}
    assert "Synthetic" not in str(homework.box)
    assert reminders[str(homework.uid)].weekdays == [0, 2, 4] and reminders[str(measure.uid)].times == [
        "08:00",
        "20:00",
    ]
    assert (measure.end - measure.start).days == 13
    page = app_page(client, "careplan:index", "/api/v1/careplan")
    assert "Synthetic skill practice" in page and "Blutdruck systolisch" in page
    client.post(reverse("careplan:index"), {"action": "tick", "uid": str(homework.uid)})
    with subject_context(alice.subject_id):
        homework.refresh_from_db()
    assert homework.done_days == [timezone.localdate().isoformat()]
    client.post(reverse("careplan:index"), {"action": "end", "uid": str(homework.uid)})
    with subject_context(alice.subject_id):
        assert not Reminder.objects.filter(ref=str(homework.uid)).exists()


def test_a_professional_suggests_a_task_and_the_person_decides(client, alice, doc):
    share = _share(alice, doc)
    doc_client = signed_in("doc@example.com")
    doc_client.post(
        reverse("care:suggest_task", args=[share.pk]),
        {"action": "add", "kind": "questionnaire", "key": "phq9", "every": "14"},
    )
    with subject_context(alice.subject_id):
        task = Task.objects.get()
        assert task.status == "suggested" and not Reminder.objects.exists()  # nothing before the yes
    assert '"kind": "tasks", "count": 1' in start_page(client)
    assert "Dr. Synthetic" in app_page(client, "careplan:index", "/api/v1/careplan")
    client.post(reverse("careplan:index"), {"action": "accept", "uid": str(task.uid)})
    with subject_context(alice.subject_id):
        assert Reminder.objects.get().ref == "phq9:14"
    page = doc_client.get(reverse("care:person", args=[share.pk]) + "?tab=plan").content.decode()
    assert "Fragebogen PHQ-9" in page and "angenommen" in page


def test_tasks_need_the_permission(client, alice, doc):
    share = _share(alice, doc, items=("values",))
    doc_client = signed_in("doc@example.com")
    doc_client.post(reverse("care:suggest_task", args=[share.pk]), {"action": "add", "kind": "homework", "title": "x"})
    with subject_context(alice.subject_id):
        assert not Task.objects.exists()


def test_notes_for_the_next_session_and_since_the_last_look(client, alice, doc):
    share = _share(alice, doc)
    page = app_page(client, "people", "/api/v1/home/people")
    assert f'"note_targets": [{{"share": {share.pk}, "name": "Dr. Synthetic"}}]' in page  # whom a note can go to
    client.post(reverse("sharing:note"), {"share": share.pk, "text": "Synthetic topic for the session"})
    with subject_context(alice.subject_id):
        from sharing.models import ShareNote

        assert "Synthetic" not in str(ShareNote.objects.get().box)
    client.post(reverse("questionnaires:fill", args=["phq9"]), {f"item-{n}": "1" for n in range(1, 10)})
    page = signed_in("doc@example.com").get(reverse("care:person", args=[share.pk])).content.decode()
    assert "Synthetic topic for the session" in page and "PHQ-9" in page
    assert "Gedanken an Selbstverletzung" not in page  # urges not shared


def test_laboratory_values_over_time(client, alice, doc):
    from types import SimpleNamespace

    from health.views import _save_lab

    request = SimpleNamespace(user=alice)
    with subject_context(alice.subject_id):
        for day, value in (("2026-06-01", 5.4), ("2026-11-01", 5.9)):
            _save_lab(
                request,
                {
                    "concept": "loinc:4548-4",
                    "value": value,
                    "unit": "%",
                    "sampled_at": f"{day}T08:00",
                    "time_known": True,
                    "tz": "Europe/Berlin",
                    "reference_low": None,
                    "reference_high": None,
                    "lab": "",
                },
            )
    share = _share(alice, doc)
    page = signed_in("doc@example.com").get(reverse("care:person", args=[share.pk]) + "?tab=values").content.decode()
    assert "Laborwerte im Verlauf" in page and "5,4" in page and "5,9" in page


def test_the_plan_over_the_api(client, alice, make_user):
    def send(path, body=None, who=client):
        return who.post(f"/api/v1/careplan{path}", body or {}, content_type="application/json")

    offer = client.get("/api/v1/careplan").json()
    assert offer["active"] == [] and len(offer["weekdays"]) == 7 and offer["measurable"] and offer["instruments"]
    assert send("", {"kind": "homework", "title": ""}).json()["saved"] is False  # the server says what is missing
    assert send("", {"kind": "training", "title": "Synthetic plan"}).json()["saved"] is False
    added = send(
        "", {"kind": "homework", "title": "Synthetic breathing", "weekdays": [0, 2], "times": ["18:00"], "days": "10"}
    )
    assert added.json()["saved"] is True
    send("", {"kind": "questionnaire", "key": "phq9", "every": "7"})
    send(
        "",
        {
            "kind": "training",
            "title": "Synthetic strength",
            "exercises": [{"name": "Squat", "sets": "3", "reps": "10", "weight": "60"}, {"name": " "}],
        },
    )
    tasks = {t["kind"]: t for t in client.get("/api/v1/careplan").json()["active"]}
    homework, questionnaire, training = tasks["homework"], tasks["questionnaire"], tasks["training"]
    assert homework["title"] == "Synthetic breathing" and "18:00" in homework["meta"] and homework["href"] == ""
    assert homework["ticked"] is False and homework["progress"]
    assert questionnaire["href"] == reverse("questionnaires:fill", args=["phq9"]) and questionnaire["link_to"] == []
    assert training["exercises"] == ["Squat: 3 × 10 · 60.0 kg"] or training["exercises"][0].startswith("Squat: 3 × 10")
    assert training["hevy"] == ""  # Hevy is not connected: not offered
    assert send(f"/{homework['uid']}/tick").json()["saved"] is True
    assert {t["uid"]: t for t in client.get("/api/v1/careplan").json()["active"]}[homework["uid"]]["ticked"] is True
    # somebody else's task, an unknown action, not a uid
    make_user("bob@example.com")
    bob = signed_in("bob@example.com")
    assert send(f"/{homework['uid']}/end", who=bob).status_code == 404
    assert send(f"/{homework['uid']}/explode").status_code == 422
    assert send("/nothing/end").status_code == 422
    send(f"/{homework['uid']}/end")
    plan = client.get("/api/v1/careplan").json()
    assert [t["uid"] for t in plan["ended"]] == [homework["uid"]]
    send(f"/{homework['uid']}/delete")
    assert client.get("/api/v1/careplan").json()["ended"] == []
