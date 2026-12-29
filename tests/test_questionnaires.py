"""
Questionnaires (ADR-0050): filling in, scores as values, the self-harm item
apart, reliable change, reminders by interval, women's health only when
switched on. All answers synthetic.
"""

import pytest
from django.urls import reverse

from core.rls import subject_context
from health.models import Observation
from reminders.models import Reminder
from sources.models import RawRecord
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def _fill(client, key, values):
    return client.post(
        reverse("questionnaires:fill", args=[key]), {f"item-{n}": str(v) for n, v in enumerate(values, start=1)}
    )


def scores(user, code):
    with subject_context(user.subject_id):
        return list(Observation.objects.filter(concept_id=code).order_by("start").values_list("value", flat=True))


def test_phq9_score_and_the_self_harm_item_apart(client, alice, settings):
    settings.KINDLY_CRISIS_HINTS = True  # the crisis hints, when switched on
    answer = _fill(client, "phq9", [1, 1, 2, 1, 0, 1, 0, 0, 1])
    assert answer.url == reverse("questionnaires:result", args=["phq9"])
    assert scores(alice, "kindly:q.phq9") == [7]
    assert scores(alice, "kindly:q.selfharm_item") == [1]
    with subject_context(alice.subject_id):
        area = RawRecord.objects.get(data_type="q_mind").payload
    assert "answers" not in area and area["total"] == 7  # the shared record has no single answers
    assert b'id="app"' in client.get(answer.url).content  # the result is a page of the app (ADR-0162)
    result = client.get("/api/v1/questionnaires/phq9/result").json()
    assert result["latest"]["band"] == "leicht" and "Telefonseelsorge" in result["help"]  # help for item 9 > 0


def test_reliable_change(client, alice):
    _fill(client, "gad7", [2, 2, 2, 2, 1, 1, 1])  # 11
    _fill(client, "gad7", [1, 1, 1, 1, 0, 1, 1])  # 6: 5 fewer, at least 4
    result = client.get("/api/v1/questionnaires/gad7/result").json()
    assert "Deutlich weniger Beschwerden" in result["change"] and "-5" in result["change"]
    assert result["help"] == ""  # no safety question in this one


def test_incomplete_answers_are_not_saved(client, alice):
    _fill(client, "gad7", [1, 1, 1])
    assert scores(alice, "kindly:q.gad7") == []


def test_womens_questionnaires_only_when_switched_on(client, alice):
    assert client.get(reverse("questionnaires:fill", args=["mrs"])).status_code == 404
    alice.womens_health = True
    alice.modules = [*alice.modules, "menopause"]
    alice.save(update_fields=["womens_health", "modules"])
    _fill(client, "mrs", [3, 1, 2, 2, 1, 1, 2, 1, 0, 1, 2])  # 16
    assert scores(alice, "kindly:q.mrs") == [16]
    assert scores(alice, "kindly:q.mrs_somatic") == [3 + 1 + 2 + 2]


def test_a_reminder_by_interval(client, alice):
    client.post(reverse("questionnaires:index"), {"key": "phq9", "every": "14"})
    with subject_context(alice.subject_id):
        reminder = Reminder.objects.get()
    assert reminder.kind == "questionnaire" and reminder.ref == "phq9:14"
    from django.utils import timezone

    from reminders.kinds import KINDS

    with subject_context(alice.subject_id):
        assert not KINDS["questionnaire"].done(reminder, timezone.localdate(), "19:00")
    _fill(client, "phq9", [0] * 9)
    with subject_context(alice.subject_id):
        assert KINDS["questionnaire"].done(reminder, timezone.localdate(), "19:00")  # filled in: not due


def test_the_questionnaires_over_the_api(client, alice):
    def send(method, path, body=None):
        return getattr(client, method)(f"/api/v1/questionnaires{path}", body or {}, content_type="application/json")

    listed = client.get("/api/v1/questionnaires").json()
    keys = [row["key"] for row in listed["rows"]]
    assert "phq9" in keys and "mrs" not in keys and listed["intervals"] == [7, 14, 30]
    assert all(row["last"] is None and row["every"] is None for row in listed["rows"])
    form = client.get("/api/v1/questionnaires/phq9").json()
    assert len(form["items"]) == 9 and form["items"][0]["options"] and form["items"][0]["days"] is None
    assert form["citation"] and form["intro"]
    # every question needs a valid answer; nothing is stored otherwise
    missing = send("post", "/phq9", {"answers": {"1": "1"}}).json()
    assert missing["saved"] is False and missing["said"][0]["level"] == "error"
    assert send("post", "/phq9", {"answers": {str(n): "9" for n in range(1, 10)}}).json()["saved"] is False
    assert scores(alice, "kindly:q.phq9") == []
    assert client.get("/api/v1/questionnaires/phq9/result").json()["latest"] is None
    assert send("post", "/phq9", {"answers": {str(n): "1" for n in range(1, 10)}}).json()["saved"] is True
    assert scores(alice, "kindly:q.phq9") == [9]
    result = client.get("/api/v1/questionnaires/phq9/result").json()
    assert result["latest"]["score"] == 9 and result["maximum"] == 27 and result["change"] == ""
    assert len(result["answers"]) == 9 and result["answers"][0]["answer"] and len(result["history"]) == 1
    assert "alice@example.com" in result["printed"]
    assert client.get("/api/v1/questionnaires").json()["rows"][keys.index("phq9")]["last"]["score"] == 9
    # the reminder: set, changed, removed
    assert send("put", "/phq9/reminder", {"every": 14}).json()["saved"] is True
    assert client.get("/api/v1/questionnaires").json()["rows"][keys.index("phq9")]["every"] == 14
    send("put", "/phq9/reminder", {"every": 5})  # not one of the intervals: no reminder
    with subject_context(alice.subject_id):
        assert not Reminder.objects.exists()
    # a questionnaire the person does not have, or that does not exist
    for path in ("/mrs", "/mrs/result", "/nothing"):
        assert client.get(f"/api/v1/questionnaires{path}").status_code == 404
    assert send("post", "/mrs", {"answers": {}}).status_code == 404
    assert send("put", "/mrs/reminder", {"every": 7}).status_code == 404
    assert client.get(reverse("questionnaires:result", args=["mrs"])).status_code == 404
