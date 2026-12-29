"""
Hevy adapter against a synthetic Hevy server (httpx.MockTransport).

The responses follow the examples in Hevy's OpenAPI specification
(developers.hevy.com/openapi.json); all values are invented.
"""

import logging
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from conftest import app_page
from core.rls import subject_context
from sources import registry
from sources.adapters import AuthError, FetchRequest, InvalidResponse, RateLimited, Strategy, TransientError
from sources.hevy.adapter import FEED_OVERLAP, HevyAdapter
from sources.models import RawRecord, SourceAction, SourceConnection
from test_sync import connect, records, runs, state, work

KEY = "hevy-synthetic-key-0000"
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
USER_ID = "9c465af3-de7d-42bc-9c7c-f0170396358b"


def workout(n: int, title="Synthetic Workout") -> dict:
    return {
        "id": f"00000000-0000-4000-8000-{n:012d}",
        "title": title,
        "start_time": "2026-11-0%dT17:00:00Z" % (n % 9 + 1),
        "end_time": "2026-11-0%dT18:00:00Z" % (n % 9 + 1),
        "updated_at": "2026-11-0%dT18:05:00Z" % (n % 9 + 1),
        "created_at": "2026-11-0%dT18:05:00Z" % (n % 9 + 1),
        "exercises": [
            {"index": 0, "title": "Bench Press (Barbell)", "sets": [{"index": 0, "weight_kg": 60, "reps": 8}]}
        ],
    }


class FakeHevy:
    """A tiny synthetic Hevy API."""

    def __init__(self):
        self.user = {"id": USER_ID, "username": "synthetic", "is_pro": True}
        self.events = [{"type": "updated", "workout": workout(n)} for n in range(1, 13)]  # 2 pages of 10
        self.lists = {
            "routines": [{"id": f"r-{n}", "title": "Synthetic routine"} for n in range(3)],
            "routine_folders": [{"id": 42, "title": "Synthetic folder"}],
            "exercise_templates": [{"id": f"{n:08X}", "title": "Synthetic exercise"} for n in range(150)],
            "body_measurements": [{"date": "2026-11-01", "weight_kg": 80.5}, {"date": "2026-11-15", "weight_kg": 80.1}],
        }
        self.requests: list[httpx.Request] = []
        self.fail_next: list[int | Exception] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.fail_next:
            failure = self.fail_next.pop(0)
            if isinstance(failure, Exception):
                raise failure
            return httpx.Response(failure, json={"error": "synthetic"})
        if request.headers.get("api-key") != KEY:
            return httpx.Response(401, json={"error": "Unauthorized"})
        path, params = request.url.path, request.url.params
        if request.method == "POST" and path == "/v1/routines":
            import json

            self.created = json.loads(request.content)
            return httpx.Response(201, json={"routine": [{"id": "synthetic-routine-1"}]})
        if request.method == "PUT" and path.startswith("/v1/routines/"):
            import json

            self.changed = (path.removeprefix("/v1/routines/"), json.loads(request.content))
            if self.changed[0] not in {r["id"] for r in self.lists["routines"]}:
                return httpx.Response(404, json={"error": "Routine not found"})
            return httpx.Response(200, json={"routine": {"id": self.changed[0]}})
        if request.method == "POST" and path == "/v1/workouts":
            import json

            self.logged = json.loads(request.content)
            return httpx.Response(201, json={"workout": [{"id": "synthetic-workout-1"}]})
        page, size = int(params.get("page", 1)), int(params.get("pageSize", 10))
        if path == "/v1/user/info":
            return httpx.Response(200, json={"data": self.user})
        if path == "/v1/workouts":
            listed = [e["workout"] for e in self.events if e.get("type") == "updated"]
            return httpx.Response(200, json=self.paginate(listed, page, size, "workouts"))
        if path == "/v1/workouts/events":
            return httpx.Response(200, json=self.paginate(self.events, page, size, "events"))
        name = path.removeprefix("/v1/")
        if name in self.lists:
            return httpx.Response(200, json=self.paginate(self.lists[name], page, size, name))
        return httpx.Response(404, json={"error": "Not found"})

    @staticmethod
    def paginate(items, page, size, field):
        count = max(1, -(-len(items) // size))
        return {"page": page, "page_count": count, field: items[(page - 1) * size : page * size]}


@pytest.fixture
def hevy():
    server = FakeHevy()
    adapter = HevyAdapter(transport=httpx.MockTransport(server.handle), sleep=lambda s: None, now=lambda: NOW)
    adapter.server = server
    return adapter


CREDS = {"api_key": KEY}


def feed(adapter, cursor=None, since=None):
    return adapter.fetch(CREDS, FetchRequest("workouts", Strategy.CHANGE_FEED, cursor=cursor, since=since))


# --- Adapter on its own ------------------------------------------------------------


def test_verify_returns_account_id_and_sends_key_as_header(hevy):
    assert hevy.verify(CREDS).external_id == USER_ID
    request = hevy.server.requests[-1]
    assert request.headers["api-key"] == KEY
    assert KEY not in str(request.url)


def test_rejected_key(hevy):
    with pytest.raises(AuthError):
        hevy.verify({"api_key": "hevy-wrong-synthetic"})


def test_account_without_pro_is_rejected(hevy):
    hevy.server.user["is_pro"] = False
    with pytest.raises(AuthError, match="Pro"):
        hevy.verify(CREDS)


def test_workout_feed_pages_and_next_position(hevy):
    first = feed(hevy, since=NOW - timedelta(days=365))
    assert len(first.records) == 10 and first.has_more
    assert first.cursor["page"] == 2
    assert hevy.server.requests[-1].url.params["since"] == "2025-11-30T12:00:00Z"

    second = feed(hevy, cursor=first.cursor)
    assert len(second.records) == 2 and not second.has_more
    # Between runs only the position remains: run start minus overlap.
    assert second.cursor == {"since": (NOW - FEED_OVERLAP).strftime("%Y-%m-%dT%H:%M:%SZ")}

    record = first.records[0]
    assert record.payload == hevy.server.events[0]["workout"]  # unchanged
    assert record.occurred_at == datetime(2026, 11, 2, 17, 0, tzinfo=UTC)
    assert record.occurred_tz == ""  # Hevy does not say


def test_next_run_asks_for_changes_since_stored_position(hevy):
    feed(hevy, cursor={"since": "2026-11-29T00:00:00Z"})
    assert hevy.server.requests[-1].url.params["since"] == "2026-11-29T00:00:00Z"


def test_deletion_events(hevy):
    hevy.server.events = [
        {"type": "deleted", "id": "efe6801c-4aee-4959-bcdd-fca3f272821b", "deleted_at": "2026-11-29T12:00:00Z"}
    ]
    [record] = feed(hevy).records
    assert record.deleted and record.key == "efe6801c-4aee-4959-bcdd-fca3f272821b"


@pytest.mark.parametrize(
    "events",
    [
        [{"type": "renamed"}],
        [{"type": "updated", "workout": "not an object"}],
        [{"type": "deleted"}],
    ],
)
def test_unusable_events_reject_the_page(hevy, events):
    hevy.server.events = events
    with pytest.raises(InvalidResponse):
        feed(hevy)


def test_lists_page_through_and_use_stable_keys(hevy):
    request = FetchRequest("exercise_templates", Strategy.FULL_LIST)
    first = hevy.fetch(CREDS, request)
    assert len(first.records) == 100 and first.has_more and first.cursor == 2
    assert hevy.server.requests[-1].url.params["pageSize"] == "100"
    second = hevy.fetch(CREDS, FetchRequest("exercise_templates", Strategy.FULL_LIST, cursor=2))
    assert len(second.records) == 50 and not second.has_more

    [folder] = hevy.fetch(CREDS, FetchRequest("routine_folders", Strategy.FULL_LIST)).records
    assert folder.key == "42"
    keys = [r.key for r in hevy.fetch(CREDS, FetchRequest("body_measurements", Strategy.FULL_LIST)).records]
    assert keys == ["2026-11-01", "2026-11-15"]  # body measurements are keyed by date


def test_rate_limit_waits_for_the_window(hevy):
    hevy.server.fail_next = [429]
    with pytest.raises(RateLimited) as error:
        hevy.verify(CREDS)
    assert error.value.retry_after == 300


def test_temporary_errors_are_retried(hevy):
    hevy.server.fail_next = [502, httpx.ConnectError("synthetic")]
    assert hevy.verify(CREDS).external_id == USER_ID
    assert len(hevy.server.requests) == 3


def test_persistent_errors_give_up_after_retries(hevy):
    hevy.server.fail_next = [503, 503, 503]
    with pytest.raises(TransientError):
        hevy.verify(CREDS)


def test_non_json_answer_is_invalid(hevy, monkeypatch):
    monkeypatch.setattr(hevy.server, "handle", lambda r: httpx.Response(200, text="<html>maintenance</html>"))
    hevy._client._transport = httpx.MockTransport(hevy.server.handle)
    with pytest.raises(InvalidResponse):
        hevy.verify(CREDS)


def test_unexpected_status_is_invalid(hevy):
    hevy.server.fail_next = [404]
    with pytest.raises(InvalidResponse):
        hevy.verify(CREDS)


# --- Together with the sync logic ---------------------------------------------------


@pytest.fixture
def installed_hevy(hevy):
    original = registry.get("hevy")
    registry.register(hevy)
    yield hevy
    registry.register(original)


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.mark.django_db
def test_full_hevy_import(installed_hevy, alice, caplog):
    connect(alice, key=KEY, source="hevy")
    with caplog.at_level(logging.DEBUG):
        work()
    with subject_context(alice.subject_id):
        from sources.crypto import account_hmac

        assert SourceConnection.objects.get().external_account_id == account_hmac(
            "hevy", USER_ID
        )  # a keyed hash, never the id itself (DA-24)
    assert len(records(alice, "workouts")) == 12
    assert len(records(alice, "routines")) == 3
    assert len(records(alice, "exercise_templates")) == 150
    assert len(records(alice, "body_measurements")) == 2
    assert state(alice, "workouts").strategy == "change_feed"
    assert all(r.status == "success" for r in runs(alice))
    assert KEY not in caplog.text


@pytest.mark.django_db
def test_hevy_changes_and_deletions_arrive_through_the_feed(installed_hevy, alice):
    connect(alice, key=KEY, source="hevy")
    work()
    server = installed_hevy.server
    changed = workout(1, title="Synthetic Workout (edited)")
    server.events = [
        {"type": "updated", "workout": changed},
        {"type": "deleted", "id": workout(2)["id"], "deleted_at": "2026-11-30T11:00:00Z"},
    ]
    server.requests.clear()
    work(alice)
    since = [r.url.params["since"] for r in server.requests if r.url.path == "/v1/workouts/events"]
    assert since == [(NOW - FEED_OVERLAP).strftime("%Y-%m-%dT%H:%M:%SZ")]
    stored = records(alice, "workouts")
    assert stored[changed["id"]].payload["title"] == "Synthetic Workout (edited)"
    assert stored[workout(2)["id"]].deleted_at is not None
    assert len(stored) == 12  # nothing duplicated


@pytest.mark.django_db
def test_hevy_account_change_stops_the_connection(installed_hevy, alice):
    connect(alice, key=KEY, source="hevy")
    work()
    installed_hevy.server.user["id"] = "11111111-2222-4333-8444-555555555555"
    work(alice)
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.get().status == "needs_attention"
        assert not RawRecord.objects.filter(data_type="workouts", deleted_at__isnull=False).exists()


# --- Structure check (probe_hevy) -----------------------------------------------------


def test_probe_prints_structure_but_never_values(hevy):
    from sources.hevy.probe import Probe

    lines = []
    Probe(hevy, CREDS, lines.append).run()
    output = "\n".join(lines)

    assert "exercises[].sets[].weight_kg: int" in output
    assert "data.id: str:uuid" in output
    assert "1. Neue Workouts erscheinen im Feed als 'updated'" in output
    for secret_or_value in [KEY, USER_ID, "Synthetic", "synthetic", "Bench", "80.5", "2026-11", workout(1)["id"]]:
        assert secret_or_value not in output, secret_or_value


def test_probe_stops_when_key_is_rejected(hevy):
    from sources.hevy.probe import Probe

    lines = []
    Probe(hevy, {"api_key": "hevy-wrong-synthetic"}, lines.append).run()
    assert "Abbruch" in lines[-1]
    assert len(hevy.server.requests) == 1


@pytest.mark.parametrize(
    "value, expected",
    [
        ("9c465af3-de7d-42bc-9c7c-f0170396358b", "str:uuid"),
        ("2026-11-30T12:00:00Z", "str:datetime-utc-z"),
        ("2026-11-30T12:00:00+01:00", "str:datetime-offset"),
        ("2026-11-30", "str:date"),
        ("Leg day", "str"),
        (80.5, "float"),
        (True, "bool"),
        (None, "null"),
    ],
)
def test_probe_kinds(value, expected):
    from sources.hevy.probe import kind

    assert kind(value) == expected


def test_probe_command_refuses_without_terminal():
    from django.core.management import CommandError, call_command

    with pytest.raises(CommandError, match="interactive"):
        call_command("probe_hevy")


@pytest.mark.django_db
def test_a_training_plan_becomes_a_hevy_routine(installed_hevy, alice):
    """ADR-0056: exercises matched to the person's own templates by name;
    the unknown one is reported, not guessed."""
    from django.urls import reverse

    from careplan.models import Task
    from sources import actions
    from sources.models import SourceAction
    from test_sharing import signed_in

    installed_hevy.server.lists["exercise_templates"] = [
        {"id": "A1", "title": "Bench Press (Barbell)"},
        {"id": "B2", "title": "Squat (Barbell)"},
        {"id": "C3", "title": "Plank"},
    ]
    connect(alice, key=KEY, source="hevy")
    work()
    client = signed_in("alice@example.com")
    client.post(
        reverse("careplan:index"),
        {
            "action": "add",
            "kind": "training",
            "title": "Synthetic strength",
            "ex_name": ["bench press (barbell)", "Plank", "Synthetic unknown"],
            "ex_sets": ["3", "2", "1"],
            "ex_reps": ["8", "1", "5"],
            "ex_weight": ["60", "", ""],
            "time": ["17:00"],
        },
    )
    with subject_context(alice.subject_id):
        task = Task.objects.get()
    assert "Synthetic strength" in app_page(client, "careplan:index", "/api/v1/careplan")
    client.post(reverse("careplan:index"), {"action": "hevy", "uid": str(task.uid)})
    from conftest import db_role

    with db_role("kindly_worker"):
        assert actions.process_pending() == 1
    body = installed_hevy.server.created["routine"]
    assert body["title"] == "Synthetic strength"
    assert [e["exercise_template_id"] for e in body["exercises"]] == ["A1", "C3"]
    assert len(body["exercises"][0]["sets"]) == 3 and body["exercises"][0]["sets"][0]["weight_kg"] == 60.0
    with subject_context(alice.subject_id):
        action = SourceAction.objects.get()
    assert action.status == "done" and action.result["missing"] == ["Synthetic unknown"]
    page = app_page(client, "careplan:index", "/api/v1/careplan")
    assert '"hevy": "done"' in page and '"hevy_missing": ["Synthetic unknown"]' in page


@pytest.mark.django_db
def test_meals_of_a_day_from_the_food_diary(alice):
    """ADR-0056: fddb's entries grouped by meal (synthetic)."""
    from datetime import date

    from health.meals import day
    from sources.sync import payload_hash

    payload = {
        "day": "2026-11-20",
        "entries": [
            {
                "name": "Synthetic oats",
                "amount": "50 g",
                "meal": "Frühstück",
                "time": "07:30",
                "kcal": 190,
                "fat": 3.5,
                "carbs": 30,
                "protein": 7,
            },
            {
                "name": "Synthetic milk",
                "amount": "200 ml",
                "meal": "Frühstück",
                "time": "07:30",
                "kcal": 130,
                "fat": 7,
                "carbs": 10,
                "protein": 7,
            },
            {
                "name": "Synthetic soup",
                "amount": "1 bowl",
                "meal": "Mittagessen",
                "time": "",
                "kcal": 300,
                "fat": 10,
                "carbs": 35,
                "protein": 12,
            },
        ],
        "totals": {"kcal": 620},
    }
    conn = connect(alice, key="fddb-synthetic", source="hevy")
    from conftest import db_role

    with db_role("kindly_owner"), subject_context(alice.subject_id):
        RawRecord.objects.create(
            subject_id=alice.subject_id,
            source="fddb",
            external_account_id="x",
            data_type="diary",
            source_key="2026-11-20",
            payload=payload,
            payload_sha256=payload_hash(payload),
            first_seen_at=NOW,
            last_seen_at=NOW,
        )
    with subject_context(alice.subject_id):
        found = day(alice.subject_id, date(2026, 11, 20))
    assert [m["name"] for m in found["meals"]] == ["Frühstück", "Mittagessen"]
    assert found["meals"][0]["kcal"] == 320 and found["totals"]["kcal"] == 620
    assert conn is not None


# --- The assistant writes to Hevy (ADR-0188) ---------------------------------------------------------------------

TEMPLATES = [
    {"id": "A1", "title": "Bench Press (Barbell)", "type": "weight_reps", "primary_muscle_group": "chest"},
    {"id": "B2", "title": "Squat (Barbell)", "type": "weight_reps", "primary_muscle_group": "quadriceps"},
    {"id": "C3", "title": "Plank", "type": "duration", "primary_muscle_group": "abdominals"},
    {"id": "D4", "title": "Running", "type": "distance_duration", "primary_muscle_group": "cardio"},
    {"id": "E5", "title": "Pull Up", "type": "bodyweight_reps", "primary_muscle_group": "lats"},
]
ROUTINE = {
    "id": "r-push",
    "title": "Synthetic Push",
    "folder_id": 42,
    "exercises": [
        {
            "index": 0,
            "title": "Bench Press (Barbell)",
            "exercise_template_id": "A1",
            "rest_seconds": 120,
            "pinned_notes": [{"id": 1, "content": "Synthetic cue"}],
            "sets": [{"index": 0, "type": "normal", "weight_kg": 50, "reps": 8}],
        }
    ],
}


@pytest.fixture
def hevy_person(installed_hevy, make_user, totp_for, monkeypatch):
    """A person with Hevy connected and the assistant allowed the area training."""
    from test_sharing import signed_in

    person = make_user("hana@example.com")
    installed_hevy.server.lists["exercise_templates"] = TEMPLATES
    installed_hevy.server.lists["routines"] = [ROUTINE]
    connect(person, key=KEY, source="hevy")
    work()
    client = signed_in("hana@example.com")
    totp_for(person)
    from django.urls import reverse

    client.post(
        reverse("assistant:settings"),
        {"action": "key", "provider": "anthropic", "api_key": "sk-synthetic-0000000000000000000000000000"},
    )
    client.post(reverse("assistant:settings"), {"action": "consent", "agree": "on"})
    client.post(reverse("assistant:settings"), {"action": "areas", "area": ["training"]})
    return person, client


def _ask(client, monkeypatch, run):
    """One chat turn in which the model calls ``run(tools)``; returns the reply as the chat shows it."""
    from django.urls import reverse

    from assistant import providers, service
    from conftest import db_role

    def model(api_key, chosen, system, history, tools, on_text, effort=""):
        run(tools)
        return providers.Answer(text="Passt das so?")

    monkeypatch.setitem(providers.PROVIDERS, "anthropic", model)
    monkeypatch.setitem(providers.COMPLETERS, "anthropic", lambda *a, **k: '{"add": []}')
    sent = client.post(reverse("assistant:send"), {"text": "Synthetic question"}).json()
    with db_role("kindly_worker"):
        service.process_pending()
    reply_id = sent["messages"][-1]["id"]
    return reply_id


def _worker():
    from conftest import db_role
    from sources import actions

    with db_role("kindly_worker"):
        actions.process_pending()


SQUAT = {"exercise": "Squat (Barbell)", "sets": [{"reps": 5, "weight_kg": 80}] * 3, "rest_seconds": 150}


@pytest.mark.django_db
def test_the_assistant_finds_exercises_and_checks_every_set(hevy_person):
    from assistant.data import Tools

    person, _client = hevy_person
    with subject_context(person.subject_id):
        assert not any("hevy" in t["name"] for t in Tools(person.subject_id, ["sleep"]).available())  # area off
        tools = Tools(person.subject_id, ["training"])
        names = {t["name"] for t in tools.available()}
        assert {"find_hevy_exercises", "get_hevy_routines", "propose_hevy_routine", "propose_hevy_workout"} <= names
        found = tools.run("find_hevy_exercises", {"query": "squat"})["exercises"]
        assert found == [
            {
                "exercise": "Squat (Barbell)",
                "kind": "weight_reps",
                "muscle": "quadriceps",
                "equipment": "",
                "own": False,
            }
        ]
        assert [
            e["exercise"] for e in tools.run("find_hevy_exercises", {"query": "", "muscle": "lats"})["exercises"]
        ] == ["Pull Up"]
        routines = tools.run("get_hevy_routines", {})["routines"]
        assert routines[0]["routine_id"] == "r-push" and routines[0]["exercises"][0]["note"] == "Synthetic cue"

        def refused(args):
            return tools.run("propose_hevy_routine", {"title": "Synthetic Legs", **args}).get("error", "")

        assert "not one of the person's Hevy exercises" in refused({"exercises": [{"exercise": "Squat", "sets": [{}]}]})
        assert "needs reps" in refused({"exercises": [{"exercise": "Squat (Barbell)", "sets": [{"weight_kg": 80}]}]})
        assert "takes no weight" in refused(
            {"exercises": [{"exercise": "Plank", "sets": [{"duration_seconds": 60, "weight_kg": 5}]}]}
        )
        assert "weight_kg" in refused(
            {"exercises": [{"exercise": "Squat (Barbell)", "sets": [{"reps": 5, "weight_kg": -1}]}]}
        )
        assert "reps_from below reps_to" in refused(
            {"exercises": [{"exercise": "Squat (Barbell)", "sets": [{"reps_from": 12, "reps_to": 8}]}]}
        )
        assert "routine_id" in refused({"routine_id": "r-unknown", "exercises": [SQUAT]})
        assert "unknown folder" in refused({"folder": "Synthetic nowhere", "exercises": [SQUAT]})
        assert tools.proposal is None
        assert "error" not in tools.run(
            "propose_hevy_routine",
            {
                "title": "Synthetic Legs",
                "folder": "synthetic folder",
                "exercises": [
                    SQUAT,
                    {"exercise": "plank", "sets": [{"duration_seconds": 90}, {"duration_seconds": 60}]},
                    {"exercise": "Bench Press (Barbell)", "sets": [{"reps_from": 8, "reps_to": 12, "weight_kg": 40}]},
                ],
            },
        )
        assert tools.proposal["routine"]["folder_id"] == 42
        assert tools.proposal["lines"] == [
            "Squat (Barbell): 3 × 5× 80 kg",
            "Plank: 1:30 min, 1:00 min",
            "Bench Press (Barbell): 8–12× 40 kg",
        ]
        assert tools.run("propose_hevy_workout", {"title": "x", "start": "", "end": "", "exercises": []}) == {
            "error": "one proposal per answer"
        }
        assert SourceAction.objects.count() == 0  # nothing is written before the person confirms


@pytest.mark.django_db
def test_a_routine_is_saved_in_hevy_only_when_the_person_confirms(hevy_person, monkeypatch):
    from django.urls import reverse

    person, client = hevy_person
    server = registry.get("hevy").server
    reply = _ask(
        client,
        monkeypatch,
        lambda tools: tools.run(
            "propose_hevy_routine",
            {"title": "Synthetic Legs", "notes": "Synthetic notes", "exercises": [SQUAT]},
        ),
    )
    assert not hasattr(server, "created")
    done = client.post(reverse("assistant:confirm", args=[reply])).json()
    assert done["proposal"]["done"] and done["proposal"]["lines"] == ["Squat (Barbell): 3 × 5× 80 kg"]
    assert client.post(reverse("assistant:confirm", args=[reply])).status_code == 400  # only once
    _worker()
    body = server.created["routine"]
    assert body["title"] == "Synthetic Legs" and body["notes"] == "Synthetic notes" and body["folder_id"] is None
    assert body["exercises"] == [
        {
            "exercise_template_id": "B2",
            "superset_id": None,
            "rest_seconds": 150,
            "sets": [
                {
                    "type": "normal",
                    "weight_kg": 80.0,
                    "reps": 5,
                    "distance_meters": None,
                    "duration_seconds": None,
                    "custom_metric": None,
                }
            ]
            * 3,
        }
    ]
    with subject_context(person.subject_id):
        action = SourceAction.objects.get(kind="hevy_write")
    assert action.status == "done" and action.result == {"id": "synthetic-routine-1"}


@pytest.mark.django_db
def test_a_changed_routine_keeps_its_folder_and_notes_and_a_cancelled_one_is_never_written(hevy_person, monkeypatch):
    from django.urls import reverse

    person, client = hevy_person
    server = registry.get("hevy").server
    change = {
        "title": "Synthetic Push",
        "routine_id": "r-push",
        "exercises": [
            {"exercise": "Bench Press (Barbell)", "sets": [{"reps": 8, "weight_kg": 52.5}] * 3, "rest_seconds": 120},
            {"exercise": "Pull Up", "sets": [{"reps": 6}, {"reps": 6, "weight_kg": 5}], "note": "Synthetic slow"},
        ],
    }
    cancelled = _ask(client, monkeypatch, lambda tools: tools.run("propose_hevy_routine", change))
    assert client.post(reverse("assistant:decline", args=[cancelled])).json()["proposal"]["declined"]
    assert client.post(reverse("assistant:confirm", args=[cancelled])).status_code == 400
    reply = _ask(client, monkeypatch, lambda tools: tools.run("propose_hevy_routine", change))
    assert client.post(reverse("assistant:confirm", args=[reply])).json()["proposal"]["done"]
    _worker()
    routine_id, body = server.changed
    assert routine_id == "r-push" and body["routine"]["folder_id"] == 42  # stays in its folder
    bench, pull = body["routine"]["exercises"]
    assert bench["pinned_notes"] == [{"content": "Synthetic cue"}]  # an exercise kept keeps its notes
    assert pull["pinned_notes"] == [{"content": "Synthetic slow"}] and pull["sets"][1]["weight_kg"] == 5.0
    with subject_context(person.subject_id):
        assert SourceAction.objects.filter(kind="hevy_write").count() == 1  # the cancelled one never went


@pytest.mark.django_db
def test_a_workout_the_person_did_is_logged_privately_in_utc(hevy_person, monkeypatch):
    from django.urls import reverse
    from django.utils import timezone

    person, client = hevy_person
    server = registry.get("hevy").server
    yesterday = timezone.localdate() - timedelta(days=1)
    from assistant.data import Tools

    with subject_context(person.subject_id):
        tools = Tools(person.subject_id, ["training"])
        future = (timezone.localdate() + timedelta(days=1)).isoformat()
        assert (
            "the workout is over"
            in tools.run(
                "propose_hevy_workout",
                {"title": "Synthetic run", "start": f"{future}T07:00", "end": f"{future}T07:30", "exercises": [SQUAT]},
            )["error"]
        )
        assert (
            "rpe"
            in tools.run(
                "propose_hevy_workout",
                {
                    "title": "Synthetic run",
                    "start": f"{yesterday}T07:00",
                    "end": f"{yesterday}T07:30",
                    "exercises": [{"exercise": "Running", "sets": [{"distance_meters": 5000, "rpe": 11}]}],
                },
            )["error"]
        )
    reply = _ask(
        client,
        monkeypatch,
        lambda tools: tools.run(
            "propose_hevy_workout",
            {
                "title": "Synthetic morning",
                "start": f"{yesterday}T07:00",
                "end": f"{yesterday}T07:45",
                "exercises": [
                    {"exercise": "Running", "sets": [{"distance_meters": 5000, "duration_seconds": 1680, "rpe": 7}]},
                    {"exercise": "Plank", "sets": [{"duration_seconds": 60}]},
                ],
            },
        ),
    )
    shown = client.post(reverse("assistant:confirm", args=[reply])).json()["proposal"]
    assert shown["lines"] == ["Running: 5000 m 28:00 min RPE 7", "Plank: 1:00 min"]
    assert "(private)" in shown["label"] or "(privat)" in shown["label"]
    _worker()
    body = server.logged["workout"]
    from datetime import UTC, datetime
    from zoneinfo import ZoneInfo

    start = datetime.combine(yesterday, datetime.min.time().replace(hour=7), tzinfo=ZoneInfo("Europe/Berlin"))
    assert body["start_time"] == start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")  # Berlin time to UTC
    assert body["is_private"] is True and body["description"] is None
    assert body["exercises"][0]["sets"][0] == {
        "type": "normal",
        "weight_kg": None,
        "reps": None,
        "distance_meters": 5000,
        "duration_seconds": 1680,
        "custom_metric": None,
        "rpe": 7,
    }
    assert "rest_seconds" not in body["exercises"][0]


@pytest.mark.django_db
def test_hevy_refusing_is_kept_without_its_own_words(hevy_person, monkeypatch):
    from django.urls import reverse

    person, client = hevy_person
    server = registry.get("hevy").server
    reply = _ask(
        client,
        monkeypatch,
        lambda tools: tools.run("propose_hevy_routine", {"title": "Synthetic Legs", "exercises": [SQUAT]}),
    )
    client.post(reverse("assistant:confirm", args=[reply]))
    server.fail_next = [400]
    _worker()
    with subject_context(person.subject_id):
        action = SourceAction.objects.get(kind="hevy_write")
    assert action.status == "failed" and action.result == {"error": "Hevy did not accept it", "detail": "HTTP 400"}


@pytest.mark.django_db
def test_after_a_confirmation_the_assistant_goes_on_by_itself_and_knows_how_it_went(hevy_person, monkeypatch):
    """request, 2026-12-16: "Nach einer Bestätigung durch mich macht der Assistent nicht automatisch weiter, ich vermute
    hier fehlt ihm eine Rückmeldung." The confirmation starts an answer; it waits for the worker and sees the result."""
    from django.urls import reverse

    from assistant import providers, service
    from assistant.views import FOLLOW_UP
    from conftest import db_role

    person, client = hevy_person
    server = registry.get("hevy").server
    reply = _ask(
        client,
        monkeypatch,
        lambda tools: tools.run("propose_hevy_routine", {"title": "Synthetic Legs", "exercises": [SQUAT]}),
    )
    seen = []

    def model(api_key, chosen, system, history, tools, on_text, effort=""):
        seen.append(history)
        return providers.Answer(text="Die Routine ist in Hevy.")

    monkeypatch.setitem(providers.PROVIDERS, "anthropic", model)
    shown = client.post(reverse("assistant:confirm", args=[reply])).json()
    assert shown["proposal"]["done"] and shown["follow"]["status"] == "pending"
    with db_role("kindly_worker"):
        assert service.process_pending() == 0  # Hevy has not been written yet: the answer waits
    assert not seen
    _worker()
    with db_role("kindly_worker"):
        assert service.process_pending() == 1
    history = seen[0]
    assert history[-1] == {"role": "user", "content": FOLLOW_UP}
    assert "Synthetic Legs" in history[-2]["content"] and "carried out successfully" in history[-2]["content"]
    follow = client.get(reverse("assistant:message", args=[shown["follow"]["id"]])).json()
    assert follow["text"] == "Die Routine ist in Hevy."
    state = client.get(reverse("assistant:state")).json()["messages"]
    assert FOLLOW_UP not in [m["text"] for m in state]  # kindly's own turn is never shown

    # a refusal reaches the assistant too, in kindly's words only
    again = _ask(
        client,
        monkeypatch,
        lambda tools: tools.run("propose_hevy_routine", {"title": "Synthetic Arms", "exercises": [SQUAT]}),
    )
    monkeypatch.setitem(providers.PROVIDERS, "anthropic", model)
    client.post(reverse("assistant:confirm", args=[again]))
    server.fail_next = [400]
    _worker()
    with db_role("kindly_worker"):
        service.process_pending()
    assert "failed (Hevy did not accept it; HTTP 400)" in seen[-1][-2]["content"]

    # a cancelled proposal starts nothing, but the next answer knows it was cancelled
    no = _ask(
        client,
        monkeypatch,
        lambda tools: tools.run("propose_hevy_routine", {"title": "Synthetic Core", "exercises": [SQUAT]}),
    )
    assert "follow" not in client.post(reverse("assistant:decline", args=[no])).json()
    monkeypatch.setitem(providers.PROVIDERS, "anthropic", model)
    client.post(reverse("assistant:send"), {"text": "Und jetzt?"})
    with db_role("kindly_worker"):
        service.process_pending()
    note = seen[-1][-2]["content"]
    assert "the person cancelled" in note and "Synthetic Core" in note
