"""
Being ill (ADR-0164): symptoms in four groups, temperature, phases of being ill, hints when to see a doctor, days of
being ill left out of the usual range, and the basal temperature marked on such days. Synthetic data only.
"""

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from conftest import login

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def _client(make_user, email="ill@example.com", modules=("diary", "illness")):
    user = make_user(email, modules=list(modules))
    client = Client()
    login(client, email)
    return user, client


def _post(client, path, body):
    return client.post(f"/api/v1/illness{path}", body, content_type="application/json").json()


def _values(user, code):
    from core.rls import subject_context
    from health.models import Observation

    with subject_context(user.subject_id):
        return dict(Observation.objects.filter(concept_id=code).values_list("day", "value"))


def test_symptoms_become_the_strongest_of_each_group_and_start_a_phase(make_user):
    user, client = _client(make_user)
    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    said = _post(client, "/day", {"day": str(yesterday), "symptoms": {"sore_throat": 2, "runny": 1, "cough_dry": 1}})
    assert said["saved"] is True
    assert _values(user, "kindly:illness.nose_throat") == {yesterday: 2}  # the strongest, not the sum
    assert _values(user, "kindly:illness.chest") == {yesterday: 1}
    assert _values(user, "kindly:illness.general") == {}  # not noted: no value, not a 0
    page = client.get("/api/v1/illness").json()
    assert page["phase"]["open"] is True and page["phase"]["start"] == str(yesterday)
    assert page["suggested"] == ["chest", "nose_throat"]  # today: yesterday's groups offered
    assert [g["key"] for g in page["groups"]] == ["general", "nose_throat", "chest", "stomach"]
    assert _values(user, "kindly:illness.sick") == {yesterday: 1}
    _post(client, "/day", {"day": str(today), "symptoms": {"sore_throat": 1}})
    assert _values(user, "kindly:illness.sick") == {yesterday: 1, today: 1}  # the open phase reaches today
    # the same day again adds an entry (request, 2026-12-13: "flexibel"); the day counts its strongest; unknown symptoms
    # and levels are dropped
    _post(client, "/day", {"day": str(today), "symptoms": {"sore_throat": 3, "made_up": 2, "runny": 7}})
    assert _values(user, "kindly:illness.nose_throat")[today] == 3
    page = client.get(f"/api/v1/illness?d={today}").json()
    assert page["entry"]["symptoms"] == {}  # the form is for a new entry
    assert [r["text"] for r in page["records"] if r["day"] == str(today)] == [
        "Halsschmerzen: stark",
        "Halsschmerzen: leicht",
    ] or [r["text"] for r in page["records"] if r["day"] == str(today)] == [
        "Halsschmerzen: leicht",
        "Halsschmerzen: stark",
    ]


def test_nothing_chosen_or_too_far_back_is_not_saved(make_user):
    _user, client = _client(make_user)
    today = timezone.localdate()
    assert _post(client, "/day", {"day": str(today), "symptoms": {}})["saved"] is False
    old = _post(client, "/day", {"day": str(today - timedelta(days=30)), "symptoms": {"runny": 1}})
    assert old["saved"] is True  # moved to the earliest day allowed, 14 days back
    page = client.get("/api/v1/illness").json()
    assert page["phase"]["start"] == str(today - timedelta(days=14))


def test_a_temperature_is_a_body_temperature_and_fever_starts_a_phase(make_user):
    user, client = _client(make_user)
    today = timezone.localdate()
    said = _post(client, "/temperature", {"day": str(today), "temperature": "38,6", "time": "00:00"})
    assert said["saved"] is True
    assert _values(user, "loinc:8310-5") == {today: 38.6}
    page = client.get("/api/v1/illness").json()
    assert page["phase"]["open"] and page["temperatures"] == [{"text": "00:00 · 38,6 °C", "fever": True}]
    assert _post(client, "/temperature", {"day": str(today), "temperature": "51"})["saved"] is False
    assert page["course"][-1]["temperature"] == "38,6 °C"


def test_a_phase_ends_goes_on_and_is_removed_with_its_days(make_user):
    user, client = _client(make_user)
    today = timezone.localdate()
    first = today - timedelta(days=3)
    assert _post(client, "/phase", {"action": "start", "day": str(first)})["saved"]
    _post(client, "/day", {"day": str(first), "symptoms": {"exhausted": 2}})
    assert not _post(client, "/phase", {"action": "start", "day": str(today)})["saved"]  # one open at a time
    _post(client, "/phase", {"action": "end", "day": str(today - timedelta(days=1))})
    assert sorted(_values(user, "kindly:illness.sick")) == [first + timedelta(days=n) for n in range(3)]
    page = client.get("/api/v1/illness").json()
    assert page["phase"] is None and len(page["past"]) == 1 and "3" in page["past"][0]
    _post(client, "/phase", {"action": "reopen"})
    assert client.get("/api/v1/illness").json()["phase"]["open"] is True
    _post(client, "/phase", {"action": "remove", "start": str(first)})
    assert _values(user, "kindly:illness.sick") == {} and _values(user, "kindly:illness.general") == {}
    assert client.get("/api/v1/illness").json()["phase"] is None


def test_hints_when_to_see_a_doctor_follow_fixed_thresholds(make_user):
    _user, client = _client(make_user)
    today = timezone.localdate()
    assert client.get("/api/v1/illness").json()["warnings"] == []
    for n in range(3):
        _post(client, "/temperature", {"day": str(today - timedelta(days=n)), "temperature": "38.2", "time": "00:00"})
    found = client.get("/api/v1/illness").json()["warnings"]
    assert len(found) == 1 and "drei Tage" in found[0]
    _post(client, "/temperature", {"day": str(today), "temperature": "39.6", "time": "00:00"})
    _post(client, "/day", {"day": str(today), "symptoms": {"breathless": 2, "diarrhoea": 3}})
    found = " ".join(client.get("/api/v1/illness").json()["warnings"])
    assert "39,5" in found and "112" in found and "Durchfall" in found


def test_the_page_belongs_to_the_module(make_user):
    _user, client = _client(make_user, modules=("diary",))
    assert client.get("/ill/").status_code in (302, 404)
    _user, on = _client(make_user, "on@example.com")
    assert on.get("/ill/").status_code == 200


def test_the_basal_temperature_is_marked_on_a_day_of_fever(make_user):
    user, client = _client(make_user, modules=("diary", "illness", "cycle"))
    user.womens_health = True
    user.save(update_fields=["womens_health"])
    today = timezone.localdate()
    page = client.get(f"/api/v1/women?d={today}").json()
    assert page["entry"]["bbt_disturbed"] is False
    _post(client, "/temperature", {"day": str(today), "temperature": "38.4", "time": "00:00"})
    assert client.get(f"/api/v1/women?d={today}").json()["entry"]["bbt_disturbed"] is True


def test_days_of_being_ill_do_not_count_for_the_usual_range():
    import numpy as np
    import pandas as pd

    from analysis import methods

    days = pd.date_range("2026-09-01", periods=90, freq="D")
    rng = np.random.default_rng(7)
    pulse = pd.Series(55 + rng.normal(0, 1, 90), index=days)
    pulse.iloc[70:77] += 12  # a week of fever: the resting pulse goes up
    ill = pd.Series(False, index=days)
    ill.iloc[70:77] = True
    plain = methods.normal_range(pulse, 60)
    skipped = methods.normal_range(pulse, 60, skip=ill)
    after = {d["day"]: d for d in skipped["days"]}
    before = {d["day"]: d for d in plain["days"]}
    last = str(days[-1].date())
    assert after[last]["high"] < before[last]["high"]  # the week of fever did not widen the range
    sick = [d for d in skipped["days"] if d["ill"]]
    assert len(sick) == 7 and not any(d["lasting"] for d in sick)  # no hint on a day of being ill
    assert any(d["lasting"] for d in plain["days"])


def test_entries_at_any_time_are_changed_and_deleted(make_user):
    """request, 2026-12-13: entries not per day but at any time; in the course every entry can be changed or deleted."""
    user, client = _client(make_user)
    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    _post(client, "/day", {"day": str(yesterday), "time": "08:00", "symptoms": {"runny": 1}})
    _post(client, "/day", {"day": str(yesterday), "time": "20:30", "symptoms": {"runny": 3, "sneezing": 2}})
    assert _values(user, "kindly:illness.nose_throat") == {yesterday: 3}  # the day's strongest
    later = _post(client, "/day", {"day": str(today), "time": "23:59", "symptoms": {"runny": 1}})
    assert later["saved"] is (timezone.localtime().strftime("%H:%M") >= "23:59")  # never in the future
    if not later["saved"]:
        assert later["said"][0]["field"] == "time"
    page = client.get("/api/v1/illness").json()
    mine = [r for r in page["records"] if r["kind"] == "symptoms"]
    assert [(r["day"], r["at"]) for r in mine][:2] == [(str(yesterday), "20:30"), (str(yesterday), "08:00")]
    evening = mine[0]
    # change: the form holds the entry, saving replaces it
    editing = client.get(f"/api/v1/illness?e={evening['id']}").json()
    assert editing["editing"] == evening["id"] and editing["day"] == str(yesterday) and editing["time"] == "20:30"
    assert editing["entry"]["symptoms"] == {"runny": 3, "sneezing": 2}
    _post(client, "/day", {"day": str(yesterday), "time": "21:00", "entry": evening["id"], "symptoms": {"runny": 2}})
    assert _values(user, "kindly:illness.nose_throat") == {yesterday: 2}
    page = client.get("/api/v1/illness").json()
    assert [(r["at"], r["text"]) for r in page["records"] if r["kind"] == "symptoms"] == [
        ("21:00", "Schnupfen oder verstopfte Nase: mittel"),
        ("08:00", "Schnupfen oder verstopfte Nase: leicht"),
    ]
    # delete
    morning = next(r for r in page["records"] if r["at"] == "08:00")
    assert client.delete(f"/api/v1/illness/entry/{morning['id']}").json()["saved"] is True
    assert [r["at"] for r in client.get("/api/v1/illness").json()["records"] if r["kind"] == "symptoms"] == ["21:00"]
    # a temperature entered by hand: changed and deleted too
    _post(client, "/temperature", {"day": str(yesterday), "temperature": "37,9", "time": "07:00"})
    temp = next(r for r in client.get("/api/v1/illness").json()["records"] if r["kind"] == "temperature")
    assert temp["id"] and temp["value"] == "37,9"
    _post(
        client, "/temperature", {"day": str(yesterday), "temperature": "38,2", "time": "07:30", "replace": temp["id"]}
    )
    temps = [r for r in client.get("/api/v1/illness").json()["records"] if r["kind"] == "temperature"]
    assert [(r["at"], r["text"]) for r in temps] == [("07:30", "38,2 °C")]
    assert client.delete(f"/api/v1/illness/entry/{temps[0]['id']}?kind=temperature").json()["saved"] is True
    assert not [r for r in client.get("/api/v1/illness").json()["records"] if r["kind"] == "temperature"]


def test_while_ill_the_start_page_leads_straight_to_the_entry(make_user):
    """request, 2026-12-14: "Wenn ich gemeldet habe, dass ich krank bin, möchte ich ein Widget haben, welches mich direkt
    zur Eingabe von Symptomen u. ä. führt." A card while a phase is open; gone when well again or without the topic."""
    user, client = _client(make_user)
    assert client.get("/api/v1/home/start").json()["ill"] is None
    today = timezone.localdate()
    _post(client, "/phase", {"action": "start", "day": str(today)})
    card = client.get("/api/v1/home/start").json()["ill"]
    assert card["heading"] == "Du bist krank: Tag 1" and card["status"] == "Heute noch nichts eingetragen."
    assert card["symptoms"] == "/ill/#ill-day" and card["temperature"] == "/ill/#ill-temperature"
    # early times: an entry later than now would lie in the future (the suite failed before 08:10, 2026-12-16)
    _post(client, "/day", {"day": str(today), "time": "00:01", "symptoms": {"runny": 2}, "tests": []})
    _post(client, "/temperature", {"day": str(today), "temperature": "38,2", "time": "00:02"})
    card = client.get("/api/v1/home/start").json()["ill"]
    assert card["status"] == "Heute einmal eingetragen, um 00:01. Temperatur 38,2 °C um 00:02."
    _post(client, "/phase", {"action": "end", "day": str(today)})
    assert client.get("/api/v1/home/start").json()["ill"] is None

    other, other_client = _client(make_user, "well@example.com", modules=("diary",))
    with __import__("core.rls", fromlist=["subject_context"]).subject_context(other.subject_id):
        from illness import service

        service.start(other.subject_id, today)
    assert other_client.get("/api/v1/home/start").json()["ill"] is None  # the topic is off
