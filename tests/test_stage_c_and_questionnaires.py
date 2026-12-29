"""
Stage C of training (ADR-0135) and the questionnaires with an unclear licence (ADR-0134), both behind operator
switches that are off by default. Synthetic data only.
"""

from datetime import date, timedelta

import pytest
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from conftest import app_page
from test_training_plan import PLAN, _pair

pytestmark = pytest.mark.django_db(databases=["default", "data"])


# --- Questionnaires (ADR-0134) ------------------------------------------------------------------------------------


def test_scoring_of_the_three_questionnaires():
    pytest.importorskip("questionnaires.licensed")  # their wording is not part of the public tree (ADR-0193)
    from questionnaires.instruments import ASRS, HIT6, MIDAS

    assert ASRS.maximum == 6 and HIT6.maximum == 78 and MIDAS.maximum == 450
    # items 1-3 count from "sometimes" (2), items 4-6 from "often" (3)
    assert ASRS.score({"1": 2, "2": 1, "3": 4, "4": 2, "5": 3, "6": 4}) == 4
    assert HIT6.score({str(k): 6 for k in range(1, 7)}) == 36
    assert HIT6.band(56) == "erhebliche Auswirkungen" or HIT6.band(56) == "substantial impact"
    assert "IV" in MIDAS.band(21) and "I:" in MIDAS.band(5)


def test_without_the_switch_they_are_not_offered(make_user):
    from questionnaires.instruments import offered
    from questionnaires.service import available

    user = make_user("mira@example.com", modules=["diary", "headache", "focus", "questionnaires"])
    assert not {"asrs", "hit6", "midas"} & set(offered())
    assert not {"asrs", "hit6", "midas"} & {i.key for i in available(user)}


@override_settings(KINDLY_LICENSED_QUESTIONNAIRES=True)
def test_with_the_switch_they_come_with_their_modules(make_user):
    pytest.importorskip("questionnaires.licensed")  # their wording is not part of the public tree (ADR-0193)
    from django.test import Client

    from conftest import login
    from core.rls import subject_context
    from health.models import Observation
    from questionnaires.service import available

    user = make_user("mira@example.com", modules=["diary", "headache", "questionnaires"])
    assert {i.key for i in available(user)} >= {"hit6", "midas"} and "asrs" not in {i.key for i in available(user)}
    client = Client()
    login(client, "mira@example.com")
    assert b'id="app"' in client.get(reverse("questionnaires:fill", args=["midas"])).content
    first = client.get("/api/v1/questionnaires/midas").json()["items"][0]
    assert first["days"] == 90 and first["options"] == []  # answered with a number of days
    client.post(reverse("questionnaires:fill", args=["midas"]), {f"item-{k}": "3" for k in range(1, 6)})
    client.post(reverse("questionnaires:fill", args=["hit6"]), {f"item-{k}": "11" for k in range(1, 7)})
    with subject_context(user.subject_id):
        assert Observation.objects.get(subject_id=user.subject_id, concept_id="kindly:q.midas").value == 15
        assert Observation.objects.get(subject_id=user.subject_id, concept_id="kindly:q.hit6").value == 66
    result = client.get("/api/v1/questionnaires/midas/result").json()
    assert (
        result["latest"]["score"] == 15
        and result["unit"] in ("Tage", "days")
        and "Grad III" in result["latest"]["band"]
    )
    assert client.get(reverse("questionnaires:fill", args=["asrs"])).status_code == 404  # no focus module


@override_settings(KINDLY_LICENSED_QUESTIONNAIRES=True)
def test_a_day_count_out_of_range_is_refused(make_user):
    pytest.importorskip("questionnaires.licensed")  # their wording is not part of the public tree (ADR-0193)
    from questionnaires.instruments import MIDAS
    from questionnaires.service import read_answers

    assert read_answers(MIDAS, {f"item-{k}": "91" if k == 1 else "0" for k in range(1, 6)}) is None
    assert read_answers(MIDAS, {f"item-{k}": "0" for k in range(1, 6)}) == {str(k): 0 for k in range(1, 6)}


# --- Stage C (ADR-0135) -------------------------------------------------------------------------------------------

ADAPT = {**PLAN, "adapt": "on", "adapt_low": "70", "adapt_high": "130", "ex_weight": ["40"]}


def _accepted(make_user, form=ADAPT):
    from careplan.models import Task
    from core.rls import subject_context

    person, coach, share, a, c = _pair(make_user)
    c.post(reverse("care:suggest_task", args=[share.pk]), form)
    with subject_context(person.subject_id):
        task = Task.objects.get(subject_id=person.subject_id)
    return person, share, task, a, c


def test_without_the_switch_the_plan_stays_as_written(make_user):
    person, share, task, a, c = _accepted(make_user)
    assert "adapt" not in task.spec  # the form's box does nothing while the switch is off
    assert 'name="adapt"' not in c.get(reverse("care:person", args=[share.pk]) + "?tab=plan").content.decode()


@override_settings(KINDLY_TRAINING_ADAPT=True)
def test_the_person_sees_the_bounds_before_accepting(make_user):
    person, share, task, a, c = _accepted(make_user)
    assert task.spec["adapt"]["low"] == 70 and task.spec["adapt"]["high"] == 130
    page = app_page(a, "careplan:index", "/api/v1/careplan")
    assert "70 %" in page and "130 %" in page


def _week(task, monday, done, effort, mood):
    days = [(monday + timedelta(days=i)).isoformat() for i in range(7)]
    task.done_days = days[:done]
    task.feedback = {d: {"effort": effort, "mood": mood} for d in days[:done]}
    task.start = monday


@override_settings(KINDLY_TRAINING_ADAPT=True)
def test_one_step_a_week_within_the_bounds(monkeypatch):
    from careplan import adapt
    from careplan.adapt import decide, scaled
    from careplan.models import Task

    monkeypatch.setattr(adapt, "_feel", lambda *a: None)

    task = Task(
        kind="training",
        start=date(2026, 11, 30),
        weekdays=[],
        spec={"adapt": {"low": 90, "high": 110}},
        subject_id="00000000-0000-0000-0000-000000000001",
    )
    today = date(2026, 12, 9)  # week of Monday 7 December; the week before starts 30 November
    _week(task, date(2026, 11, 30), 7, 5, 3)
    assert decide(task, today, 100) == (105, ["steady"])
    assert decide(task, today, 108) == (110, ["steady", "bound"])
    _week(task, date(2026, 11, 30), 7, 9, 2)
    assert decide(task, today, 100) == (90, ["hard"])
    _week(task, date(2026, 11, 30), 2, 4, 2)
    assert decide(task, today, 100)[1] == ["few"]
    _week(task, date(2026, 11, 30), 7, 5, 0)
    assert decide(task, today, 100)[1] == ["mood"]
    assert scaled([{"name": "Kniebeuge", "sets": 3, "reps": 10, "weight_kg": 40}], 90) == [
        {"name": "Kniebeuge", "sets": 3, "reps": 9, "weight_kg": 36.0}
    ]


@override_settings(KINDLY_TRAINING_ADAPT=True)
def test_the_week_is_stored_the_person_can_keep_last_weeks_amount_the_professional_sees_it(make_user):
    from careplan import adapt
    from core.rls import subject_context

    person, share, task, a, c = _accepted(make_user)
    a.post(reverse("careplan:index"), {"uid": task.uid, "action": "accept"})
    today = timezone.localdate()
    with subject_context(person.subject_id):
        task.refresh_from_db()
        last = adapt.week_key(today - timedelta(days=7))
        task.spec = {**task.spec, "adapt": {**task.spec["adapt"], "weeks": {last: {"level": 100, "why": ["start"]}}}}
        monday = today - timedelta(days=today.weekday())
        _week(task, monday - timedelta(days=7), 1, 9, 0)  # one hard session with worse mood
        task.save()
    page = app_page(a, "careplan:index", "/api/v1/careplan")
    assert "Diese Woche: 90 % des Plans" in page and '"can_keep": true' in page and "Kniebeuge: 3 × 9 ·" in page
    a.post(reverse("careplan:index"), {"uid": task.uid, "action": "keep"})
    with subject_context(person.subject_id):
        task.refresh_from_db()
    week = task.spec["adapt"]["weeks"][adapt.week_key(today)]
    assert week["level"] == 100 and week["kept"]
    pro = c.get(reverse("care:person", args=[share.pk]) + "?tab=plan").content.decode()
    assert "Menge je Woche" in pro and "letzten Woche zu behalten" in pro


@override_settings(KINDLY_TRAINING_ADAPT=True)
def test_thoughts_of_self_harm_pause_it_and_show_help(make_user, settings):
    settings.KINDLY_CRISIS_HINTS = True  # the crisis hints, when switched on
    from careplan import adapt
    from core.rls import subject_context
    from questionnaires.service import submit

    person, share, task, a, c = _accepted(make_user)
    a.post(reverse("careplan:index"), {"uid": task.uid, "action": "accept"})
    with subject_context(person.subject_id):
        submit(person.subject_id, "phq9", {str(k): (1 if k == 9 else 0) for k in range(1, 10)})
        task.refresh_from_db()
        task.spec = {
            **task.spec,
            "adapt": {
                **task.spec["adapt"],
                "weeks": {adapt.week_key(timezone.localdate() - timedelta(days=7)): {"level": 110, "why": ["steady"]}},
            },
        }
        task.save()
    page = app_page(a, "careplan:index", "/api/v1/careplan")
    with subject_context(person.subject_id):
        task.refresh_from_db()
    week = task.spec["adapt"]["weeks"][adapt.week_key(timezone.localdate())]
    assert week["paused"] and week["level"] == 110
    assert "0800 111 0 111" in page


# --- Stage C on the person's own decision (ADR-0136) --------------------------------------------------------------


@override_settings(KINDLY_TRAINING_ADAPT=True)
def test_the_person_lets_kindly_adapt_their_own_plan_and_can_stop_it(make_user):
    from django.test import Client

    from careplan.models import Task
    from conftest import login
    from core.rls import subject_context

    person = make_user("own@example.com", modules=["plan"])
    client = Client()
    login(client, "own@example.com")
    assert '"adapt_allowed": true' in app_page(client, "careplan:index", "/api/v1/careplan")
    client.post(reverse("careplan:index"), {**PLAN, "adapt": "on", "adapt_low": "40", "adapt_high": "200"})
    with subject_context(person.subject_id):
        task = Task.objects.get(subject_id=person.subject_id)
    assert task.origin == "self" and task.spec["adapt"]["low"] == 50 and task.spec["adapt"]["high"] == 150
    page = app_page(client, "careplan:index", "/api/v1/careplan")
    assert "Diese Woche: 100 % des Plans" in page and '"adapt_switch": "off"' in page
    client.post(reverse("careplan:index"), {"uid": task.uid, "action": "adapt_off"})
    with subject_context(person.subject_id):
        task.refresh_from_db()
    assert task.spec["adapt"]["off"] and task.spec["adapt"]["weeks"]  # stopped, the weeks so far stay
    page = app_page(client, "careplan:index", "/api/v1/careplan")
    assert "Diese Woche:" not in page and '"adapt_switch": "on"' in page and '"adapt_stopped": true' in page
    client.post(reverse("careplan:index"), {"uid": task.uid, "action": "adapt_on"})
    with subject_context(person.subject_id):
        task.refresh_from_db()
    assert "off" not in task.spec["adapt"] and task.spec["adapt"]["low"] == 50


@override_settings(KINDLY_TRAINING_ADAPT=True)
def test_an_own_plan_can_be_switched_on_later_but_not_a_professionals_plan_without_bounds(make_user):
    from careplan.models import Task
    from core.rls import subject_context

    person, share, task, a, c = _accepted(make_user, form=PLAN)  # the professional did not allow adapting
    a.post(reverse("careplan:index"), {"uid": task.uid, "action": "accept"})
    assert '"adapt_switch": "on"' not in app_page(a, "careplan:index", "/api/v1/careplan")
    a.post(reverse("careplan:index"), {"uid": task.uid, "action": "adapt_on"})
    a.post(reverse("careplan:index"), {**PLAN, "title": "Eigener Plan"})
    with subject_context(person.subject_id):
        task.refresh_from_db()
        own = Task.objects.get(subject_id=person.subject_id, origin="self")
    assert "adapt" not in task.spec
    assert '"adapt_switch": "on"' in app_page(a, "careplan:index", "/api/v1/careplan")
    a.post(reverse("careplan:index"), {"uid": own.uid, "action": "adapt_on", "adapt_low": "90", "adapt_high": "110"})
    with subject_context(person.subject_id):
        own.refresh_from_db()
    assert own.spec["adapt"]["low"] == 90 and own.spec["adapt"]["high"] == 110


def test_without_the_switch_the_person_cannot_start_it(make_user):
    from django.test import Client

    from conftest import login

    make_user("own@example.com", modules=["plan"])
    client = Client()
    login(client, "own@example.com")
    assert '"adapt_allowed": false' in app_page(client, "careplan:index", "/api/v1/careplan")


def test_self_experiments_are_listed_under_goals_and_marked(make_user):
    """request, 2026-12-09: goals from self-experiments are listed under goals too."""
    from django.test import Client

    from conftest import login

    make_user("exp@example.com")
    client = Client()
    login(client, "exp@example.com")
    client.post(
        reverse("goals:experiments"),
        {"action": "experiment", "title": "Kein Kaffee nach 14 Uhr", "outcome": ["loinc:93832-4"], "days": "14"},
    )
    assert b'id="app"' in client.get(reverse("goals:index")).content  # a page of the app (ADR-0162)
    [trial] = client.get("/api/v1/goals").json()["experiments"]  # self-experiments are goals too, marked by the app
    assert trial["title"] == "Kein Kaffee nach 14 Uhr" and trial["watched"] == ["Schlafdauer"] and trial["running"]
