"""
Reminders (ADR-0048): due on the start page and in the header, done by the
thing itself or by hand, by email without content and only once. All values
synthetic.
"""

from datetime import timedelta

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from conftest import start_page
from core.rls import subject_context
from reminders.models import Reminder
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com", view_mode="simple")  # the start page with "Today"


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def _earlier(minutes=10) -> str:
    return (timezone.localtime() - timedelta(minutes=minutes)).strftime("%H:%M")


def _later(minutes=120) -> str:
    return min((timezone.localtime() + timedelta(minutes=minutes)).strftime("%H:%M"), "23:59")


def test_an_own_reminder_is_due_and_done_by_hand(client, alice):
    if timezone.localtime().hour == 0 and timezone.localtime().minute < 15:
        pytest.skip("too close to midnight")
    client.post(
        reverse("reminders:index"),
        {"action": "add", "kind": "own", "title": "Synthetic water plants", "time": [_earlier()]},
    )
    with subject_context(alice.subject_id):
        reminder = Reminder.objects.get()
    assert "Synthetic" not in str(reminder.box)  # the text is encrypted
    page = start_page(client)
    assert "Synthetic water plants" in page and 'class="due-dot"' in page
    client.post(
        reverse("reminders:mark"),
        {"uid": str(reminder.uid), "day": timezone.localdate().isoformat(), "time": reminder.times[0], "next": "/"},
    )
    assert "due-dot" not in start_page(client)


def test_a_later_reminder_is_not_due_yet(client, alice):
    if timezone.localtime().hour >= 21:
        pytest.skip("too close to midnight")
    client.post(
        reverse("reminders:index"), {"action": "add", "kind": "own", "title": "Synthetic later", "time": [_later()]}
    )
    page = start_page(client)
    assert "Synthetic later" in page and "due-dot" not in page


def test_a_checkin_is_done_by_the_diary_entry(client, alice):
    if timezone.localtime().hour == 0 and timezone.localtime().minute < 15:
        pytest.skip("too close to midnight")
    client.post(reverse("reminders:index"), {"action": "add", "kind": "checkin", "time": [_earlier()]})
    assert "due-dot" in start_page(client)
    from mind.diary import save

    with subject_context(alice.subject_id):
        save(alice.subject_id, kind="moment", moment=timezone.now(), ratings={"general.mood": 60}, texts={})
    assert "due-dot" not in start_page(client)


def test_reminders_by_email_say_nothing_and_come_once(client, alice):
    if timezone.localtime().hour == 0 and timezone.localtime().minute < 15:
        pytest.skip("too close to midnight")
    from reminders.mail import send_due

    client.post(
        reverse("reminders:index"),
        {"action": "add", "kind": "own", "title": "Synthetic secret pill", "time": [_earlier()], "email": "on"},
    )
    client.post(
        reverse("reminders:index"), {"action": "add", "kind": "own", "title": "Synthetic quiet", "time": [_earlier()]}
    )
    mail.outbox.clear()
    assert send_due() == 1 and len(mail.outbox) == 1
    assert "Synthetic" not in mail.outbox[0].body and "alice@example.com" in mail.outbox[0].to
    assert send_due() == 0  # not twice


def test_the_reminders_page_is_the_apps_and_acts_over_the_api(client, alice, make_user):
    if timezone.localtime().hour == 0 and timezone.localtime().minute < 15:
        pytest.skip("too close to midnight")
    assert '"frame": "reminders"' in client.get(reverse("reminders:index")).content.decode()

    def send(path, body=None):
        return client.post(f"/api/v1/reminders{path}", body or {}, content_type="application/json")

    refused = send("", {"kind": "own", "title": "", "times": [_earlier()]}).json()
    assert refused["saved"] is False and refused["said"][0]["level"] == "error"
    assert send("", {"kind": "medication", "title": "x", "times": ["08:00"]}).json()["saved"] is False  # not set here
    added = send("", {"kind": "own", "title": "Synthetic plants", "times": [_earlier()], "weekdays": [], "email": True})
    assert added.json()["saved"] is True
    found = client.get("/api/v1/reminders").json()
    [row] = found["rows"]
    assert row["title"] == "Synthetic plants" and row["own"] and row["active"] and row["by_email"]
    assert row["days"] == "jeden Tag" and {k["key"] for k in found["kinds"]} >= {"own"} and len(found["weekdays"]) == 7
    [due] = found["today"]
    assert due["state"] == "open" and due["title"] == "Synthetic plants"
    with subject_context(alice.subject_id):
        assert "Synthetic" not in str(Reminder.objects.get().box)  # the text is encrypted
    # not today, then nothing is open any more
    settled = send("/done", {"uid": due["uid"], "day": due["day"], "time": due["time"], "state": "dismissed"})
    assert settled.json() == {"done": True}
    assert client.get("/api/v1/reminders").json()["today"][0]["state"] == "dismissed"
    # pause, no email, delete; nobody else's reminder
    send(f"/{row['uid']}/toggle")
    send(f"/{row['uid']}/email")
    now = client.get("/api/v1/reminders").json()["rows"][0]
    assert now["active"] is False and now["by_email"] is False
    make_user("bob@example.com")
    bob = signed_in("bob@example.com")
    assert bob.post(f"/api/v1/reminders/{row['uid']}/delete", {}, content_type="application/json").status_code == 404
    assert send(f"/{row['uid']}/explode").status_code == 422
    assert send(f"/{row['uid']}/delete").json()["saved"] is True
    assert client.get("/api/v1/reminders").json()["rows"] == []
