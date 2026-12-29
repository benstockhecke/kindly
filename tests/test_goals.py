"""
Goals, self-experiments and training load (ADR-0055). All values synthetic.
"""

import random
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import start_page
from core.rls import subject_context
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def _values(alice, code, values_by_back):
    from health.manual import ACCOUNT, MEASUREMENT, SOURCE
    from health.mapping import map_pending
    from mind.diary import save  # noqa: F401 - ensure models are loaded
    from sources.models import RawRecord
    from sources.sync import payload_hash

    today = timezone.localdate()
    with subject_context(alice.subject_id):
        for back, value in values_by_back.items():
            day = today - timedelta(days=back)
            payload = {"measured_at": f"{day.isoformat()}T08:00", "tz": "Europe/Berlin", "values": {code: value}}
            RawRecord.objects.create(
                subject_id=alice.subject_id,
                source=SOURCE,
                external_account_id=ACCOUNT,
                data_type=MEASUREMENT,
                source_key=f"syn-{code}-{back}",
                payload=payload,
                payload_sha256=payload_hash(payload),
                occurred_at=timezone.now(),
                occurred_tz="Europe/Berlin",
                first_seen_at=timezone.now(),
                last_seen_at=timezone.now(),
            )
        map_pending(RawRecord.objects.filter(subject_id=alice.subject_id))


def test_compare_two_phases():
    from goals.service import compare, verdict

    random.seed(3)
    before = [60 + random.gauss(0, 3) for _ in range(14)]
    during = [70 + random.gauss(0, 3) for _ in range(14)]
    result = compare(before, during)
    assert result["difference"] > 5 and result["g"] > 1 and verdict(result) == "clear"
    same = compare(before, [v + random.gauss(0, 0.5) for v in before])
    assert verdict(same) == "none"
    assert verdict(compare(before[:3], during)) == "few"


def test_goal_pages_and_experiment(client, alice):
    page = client.get(reverse("goals:index"))  # goals under "Plan", self-experiments under "Insights" (ADR-0119)
    assert page.status_code == 200 and client.get(reverse("goals:experiments")).status_code == 200
    client.post(
        reverse("goals:experiments"),
        {"action": "experiment", "title": "Synthetic no coffee after 2 pm", "outcome": ["loinc:93832-4"], "days": "14"},
    )
    from goals.models import Experiment

    with subject_context(alice.subject_id):
        experiment = Experiment.objects.get()
    assert "Synthetic" not in str(experiment.box)
    alice.view_mode = "simple"
    alice.save(update_fields=["view_mode"])
    assert "Selbstversuch „Synthetic no coffee after 2 pm“: Tag 1 von 14" in start_page(client)


def test_goal_status_with_a_trend(alice):
    from goals.models import Goal
    from goals.service import goal_status

    # weight falling by 0.1 kg a day over 40 days, from 90
    _values(alice, "loinc:29463-7", {back: 86 + back * 0.1 for back in range(40)})
    with subject_context(alice.subject_id):
        goal = Goal.objects.create(
            subject_id=alice.subject_id,
            concept="loinc:29463-7",
            target=80,
            start_value=90,
            by_date=timezone.localdate() + timedelta(days=14),
        )
        status = goal_status(goal, timezone.localdate())
    assert status["down"] and not status["reached"] and -0.8 < status["per_week"] < -0.6
    assert status["eta"] > timezone.localdate() and status["too_fast"]  # 6 kg in two weeks


def test_training_load():
    from health import load

    class Fake:
        pass

    today = timezone.localdate()
    original = load.daily_load
    load.daily_load = lambda subject_id, start, end: (
        {today - timedelta(days=d): 60.0 for d in range(0, 120, 2)},
        load.DURATION,
    )
    try:
        result = load.series(None, today)
    finally:
        load.daily_load = original
    assert result["by_minutes"] and 20 < result["ctl"] < 35 and len(result["points"]) == 90


def test_goals_and_self_experiments_over_the_api(client, alice):
    from goals.models import Experiment, Goal

    def send(method, path, body=None):
        return getattr(client, method)(f"/api/v1/goals{path}", body or {}, content_type="application/json")

    _values(alice, "loinc:29463-7", {back: 86 + back * 0.1 for back in range(40)})
    page = client.get("/api/v1/goals").json()
    assert page["goals"] == [] and page["experiments"] == []
    assert any(i["code"] == "loinc:29463-7" for g in page["choices"]["groups"] for i in g["items"])
    assert [c["code"] for c in page["choices"]["common"]] == ["loinc:29463-7"] and page["choices"]["common"][0]["short"]
    # a goal as typed; an ambiguous or implausible number is said, not stored
    assert send("post", "", {"concept": "loinc:29463-7", "target": "1.234"}).json()["saved"] is False
    assert send("post", "", {"concept": "loinc:29463-7", "target": "9000"}).json()["saved"] is False
    assert send("post", "", {"concept": "kindly:nothing", "target": "80"}).json()["saved"] is False
    by = (timezone.localdate() + timedelta(days=14)).isoformat()
    assert send("post", "", {"concept": "loinc:29463-7", "target": "80", "by_date": by}).json()["saved"] is True
    [goal] = client.get("/api/v1/goals").json()["goals"]
    assert goal["values"] and goal["summary"].startswith("Bisher 86") and "Ziel 80,0 kg" in goal["summary"]
    assert "Bis " in goal["summary"] and goal["trend"].startswith("Trend: -0,7 pro Woche")
    assert (
        goal["needed"]
        and "schneller als" in goal["warning"]
        and goal["href"] == reverse("health:concept", args=["loinc:29463-7"])
    )
    send("post", "", {"concept": "loinc:29463-7", "target": "82"})  # one goal per value: the target is replaced
    with subject_context(alice.subject_id):
        assert [float(g.target) for g in Goal.objects.all()] == [82]
    # a self-experiment: a title and one to four values
    assert send("post", "/experiments", {"title": "", "outcomes": ["loinc:29463-7"]}).json()["saved"] is False
    assert send("post", "/experiments", {"title": "Synthetic", "outcomes": []}).json()["saved"] is False
    started = send(
        "post",
        "/experiments",
        {"title": "Synthetic walk", "change": "daily", "outcomes": ["loinc:29463-7"], "days": "200"},
    )
    assert started.json()["saved"] is True
    with subject_context(alice.subject_id):
        experiment = Experiment.objects.get()
    assert experiment.days == 90 and "Synthetic" not in str(experiment.box)
    [trial] = client.get("/api/v1/goals/experiments").json()["experiments"]
    assert trial["title"] == "Synthetic walk" and trial["change"] == "daily" and "Tag 1 von 90" in trial["when"]
    [row] = trial["results"]
    assert row["measured"] is False and "zu wenige Tage" in row["verdict"] and row["clear"] is False
    assert client.get("/api/v1/goals").json()["experiments"][0]["results"] == []  # evaluated on their own page
    assert send("delete", f"/experiments/{trial['uid']}").json()["saved"] is True
    assert client.get("/api/v1/goals/experiments").json()["experiments"] == []
    assert send("delete", "/experiments/not-a-uid").status_code == 422
    assert send("delete", f"/{goal['id']}").json()["saved"] is True
    assert client.get("/api/v1/goals").json()["goals"] == []


def test_goals_of_others_stay_theirs(client, alice, make_user):
    from goals.models import Goal

    _values(alice, "loinc:29463-7", {0: 86})
    client.post("/api/v1/goals", {"concept": "loinc:29463-7", "target": "80"}, content_type="application/json")
    with subject_context(alice.subject_id):
        pk = Goal.objects.get().pk
    make_user("bob@example.com")
    bob = signed_in("bob@example.com")
    assert bob.get("/api/v1/goals").json()["goals"] == []
    bob.delete(f"/api/v1/goals/{pk}")
    with subject_context(alice.subject_id):
        assert Goal.objects.filter(pk=pk).exists()
