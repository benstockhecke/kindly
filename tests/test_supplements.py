"""
Supplements (ADR-0063): a kind of medication with the same plan, intake
and sharing; intake without reminder. All values synthetic.
"""

import pytest
from django.urls import reverse

from conftest import report_page
from core.rls import subject_context
from meds.models import Medication
from reminders.models import Reminder
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com", modules=["diary", "visit", "meds"])


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def _add(client, **extra):
    data = {
        "action": "add",
        "name": "Synthetic D3",
        "strength": "1000 IU",
        "dose": "1 capsule",
        "form": "tablet",
        "time": ["08:00"],
        "kind": "supplement",
    }
    data.update(extra)
    return client.post(reverse("meds:index"), data)


def test_a_supplement_without_reminder(client, alice):
    _add(client)
    with subject_context(alice.subject_id):
        med = Medication.objects.get()
        assert med.kind == "supplement" and med.remind is False and med.times == ["08:00"]
        assert not Reminder.objects.exists()  # no reminder, but still in the plan
    page = client.get("/api/v1/meds?only=supplement").json()  # a page of their own (request, 2026-12-07
    [card] = page["current"]
    assert card["label"] == "Synthetic D3 1000 IU" and card["unreminded"] is True  # "without reminder: tick it off"
    assert [p["slot"] for p in page["plan"]] == ["08:00"]  # to tick off today
    assert client.get("/api/v1/meds").json()["current"] == []


def test_a_supplement_with_reminder_and_a_medication(client, alice):
    _add(client, remind="on")
    client.post(
        reverse("meds:index"),
        {"action": "add", "name": "Synthetamol", "time": ["20:00"], "form": "tablet", "remind": "on"},
    )
    with subject_context(alice.subject_id):
        assert Reminder.objects.count() == 2
        assert Medication.objects.get(kind="medication").remind
    page = report_page(client)
    table = page.split('<article class="report">')[1].split("<table")[
        1
    ]  # the print frame is a table of its own (DR-25)
    assert table.index("Synthetamol") < table.index("Nahrungsergänzung") < table.index("Synthetic D3")


def test_the_form_follows_the_chosen_kind(client):
    # the app's form takes the kind from the address and reminds for medications only (frontend/: meds); here:
    # both pages are the app's, each with its own tabs
    for name, frame in (("meds:supplements", "supplements"), ("meds:index", "meds")):
        page = client.get(reverse(name) + "?add=supplement").content.decode()
        assert 'id="app"' in page and f'"frame": "{frame}"' in page


def test_switching_the_reminder_off_removes_it(client, alice):
    _add(client, remind="on")
    with subject_context(alice.subject_id):
        med = Medication.objects.get()
    client.post(
        reverse("meds:index"),
        {
            "action": "edit",
            "uid": str(med.uid),
            "name": "Synthetic D3",
            "time": ["08:00"],
            "form": "tablet",
            "kind": "supplement",
        },
    )
    with subject_context(alice.subject_id):
        assert not Reminder.objects.exists()
