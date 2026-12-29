"""
Tasks of kindly's plan in Todoist and Habitify, both ways (ADR-0139), against synthetic servers.
"""

import json
from datetime import timedelta

import httpx
import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, db_role
from core.rls import subject_context
from sources import actions, registry, todo
from sources.habitify.adapter import HabitifyAdapter
from sources.models import SourceAction, SourceConnection
from sources.todoist.adapter import TodoistAdapter
from test_habitify import KEY
from test_habitify import Server as HabitifyBase
from test_sharing import signed_in
from test_sync import work
from test_tasks import TodoistServer, connect, iso

pytestmark = pytest.mark.django_db(databases=["default", "data"])
PLAN = {
    "action": "add",
    "kind": "homework",
    "title": "Rückenübungen nach Physio",
    "time": "17:00",
    "weekday": ["0", "3"],
}


class Todoist(TodoistServer):
    def __init__(self):
        super().__init__()
        self.closed = []

    def handle(self, request):
        path = request.url.path.removeprefix("/api/v1")
        if path.endswith("/close") and request.method == "POST":
            self.closed.append(path.split("/")[2])
            return httpx.Response(204)
        return super().handle(request)


class Habitify(HabitifyBase):
    def __init__(self):
        super().__init__()
        self.created, self.logged, self.done = [], [], set()

    def handle(self, request):
        path = request.url.path.removeprefix("/v2")
        if path == "/habits" and request.method == "POST":
            self.created.append(json.loads(request.content))
            return httpx.Response(201, json={"data": {"id": "hx", "name": "x"}})
        if path.endswith("/logs/complete"):
            day = json.loads(request.content)["targetDate"]
            self.logged.append((path.split("/")[2], day))
            return httpx.Response(409 if day in self.done else 201, json={"message": "ok"})
        if path == "/habits/journal":
            day = request.url.params["date"]
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "hx",
                            "name": "x",
                            "status": "completed" if day in self.done else "inprogress",
                            "type": "good",
                        }
                    ]
                },
            )
        return super().handle(request)


@pytest.fixture
def todoist():
    server = Todoist()
    adapter = TodoistAdapter(transport=httpx.MockTransport(server.handle), sleep=lambda s: None)
    adapter.server = server
    original = registry.get("todoist")
    registry.register(adapter)
    yield adapter
    registry.register(original)


@pytest.fixture
def habitify():
    server = Habitify()
    adapter = HabitifyAdapter(transport=httpx.MockTransport(server.handle), sleep=lambda s: None)
    adapter.server = server
    original = registry.get("habitify")
    registry.register(adapter)
    yield adapter
    registry.register(original)


@pytest.fixture
def kim(make_user):
    from conftest import TEST_MODULES

    return make_user("kim@example.com", modules=(*TEST_MODULES, "plan", "habits"))


def worker():
    with db_role("kindly_worker"):
        actions.process_pending()


def _task(kim):
    from careplan.models import Task

    with subject_context(kim.subject_id):
        return Task.objects.get(subject_id=kim.subject_id)


def test_a_plan_task_in_todoist_both_ways(todoist, kim):
    conn = connect(kim, "todoist")
    work()
    client = signed_in("kim@example.com")
    client.post(reverse("careplan:index"), PLAN)
    task = _task(kim)
    page = app_page(client, "careplan:index", "/api/v1/careplan")
    assert '"link_to": []' in page  # Todoist: first choose where kindly's tasks go
    with subject_context(kim.subject_id):
        todo.set_target(SourceConnection.objects.get(pk=conn.pk), "p2")
    page = app_page(client, "careplan:index", "/api/v1/careplan")
    assert '"link_to": [{"source": "todoist", "label": "Todoist (Gesundheit)"' in page
    client.post(reverse("careplan:index"), {"uid": task.uid, "action": "link", "source": "todoist", "title": "Rücken"})
    worker()
    sent = todoist.server.created[-1]
    assert sent == {"content": "Rücken", "project_id": "p2", "due_string": "every mon, thu at 17:00", "due_lang": "en"}
    page = app_page(client, "careplan:index", "/api/v1/careplan")
    assert '"links": [{"source": "todoist", "label": "Todoist", "status": "done"}]' in page

    # done in Todoist: ticked in kindly
    todoist.server.completed.append({"id": "new1", "completed_at": iso(timezone.now() - timedelta(minutes=5))})
    work(kim)
    client.get("/api/v1/careplan")  # looking at the plan ticks what was done there
    assert timezone.localdate().isoformat() in _task(kim).done_days
    # ticked in kindly although done there: Todoist is not closed again (it would skip to the next day)
    client.post(reverse("careplan:index"), {"uid": task.uid, "action": "tick"})
    worker()
    assert todoist.server.closed == []


def test_ticked_in_kindly_is_closed_in_todoist_and_the_link_can_end(todoist, kim):
    conn = connect(kim, "todoist")
    work()
    with subject_context(kim.subject_id):
        todo.set_target(SourceConnection.objects.get(pk=conn.pk), "p2")
    client = signed_in("kim@example.com")
    client.post(reverse("careplan:index"), PLAN)
    task = _task(kim)
    client.post(reverse("careplan:index"), {"uid": task.uid, "action": "link", "source": "todoist", "title": "x"})
    with subject_context(kim.subject_id):
        assert not SourceAction.objects.filter(kind="link_task").exists()  # the title was too short
    client.post(reverse("careplan:index"), {"uid": task.uid, "action": "link", "source": "todoist", "title": "Rücken"})
    worker()
    client.post(reverse("careplan:index"), {"uid": task.uid, "action": "tick"})
    worker()
    assert todoist.server.closed == ["new1"]
    client.post(reverse("careplan:index"), {"uid": task.uid, "action": "unlink", "source": "todoist"})
    page = app_page(client, "careplan:index", "/api/v1/careplan")
    assert '"links": []' in page and '"link_to": [{"source": "todoist"' in page


def test_a_plan_task_as_a_habit_in_habitify_both_ways(habitify, kim):
    connect_habitify(kim)
    work()
    client = signed_in("kim@example.com")
    client.post(reverse("careplan:index"), PLAN)
    task = _task(kim)
    client.post(reverse("careplan:index"), {"uid": task.uid, "action": "link", "source": "habitify", "title": "Rücken"})
    worker()
    created = habitify.server.created[-1]
    # Habitify counts Sunday as 0: Monday and Thursday are 1 and 4
    assert created["name"] == "Rücken" and created["type"] == "good"
    assert created["occurrence"] == {"type": "weekDays", "days": [1, 4]}
    client.post(reverse("careplan:index"), {"uid": task.uid, "action": "tick"})
    worker()
    today = timezone.localdate().isoformat()
    assert habitify.server.logged == [("hx", today)]
    # done in Habitify yesterday: ticked in kindly (from the plan's start on only)
    yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
    habitify.server.done |= {yesterday, today}
    with subject_context(kim.subject_id):
        from careplan.models import Task

        Task.objects.filter(pk=task.pk).update(start=timezone.localdate() - timedelta(days=3))
    work(kim)
    client.get("/api/v1/careplan")  # looking at the plan ticks what was done there
    assert yesterday in _task(kim).done_days


def connect_habitify(user):
    from sources import crypto
    from sources.models import SourceCredential

    with subject_context(user.subject_id):
        conn = SourceConnection.objects.create(subject_id=user.subject_id, source="habitify", initial_depth_days=30)
        key_id, ciphertext = crypto.encrypt({"api_key": KEY}, subject_id=user.subject_id, connection_id=conn.pk)
        SourceCredential.objects.create(
            subject_id=user.subject_id, connection=conn, key_id=key_id, ciphertext=ciphertext
        )
    return conn


def test_the_assistant_proposes_a_habit_and_habitify_gets_it_with_the_settings(habitify, kim, monkeypatch, totp_for):
    """ADR-0170: one new good habit, only after the person confirms; area and reminder from their settings."""
    from assistant import providers, service
    from assistant.data import Tools
    from sources import crypto, write_settings
    from sources.models import SourceCredential
    from test_habitify import KEY

    with subject_context(kim.subject_id):
        assert "error" in Tools(kim.subject_id, ["habits"]).run("propose_habit", {"title": "Abends dehnen"})
        conn = SourceConnection.objects.create(subject_id=kim.subject_id, source="habitify", initial_depth_days=3)
        key_id, ciphertext = crypto.encrypt({"api_key": KEY}, subject_id=kim.subject_id, connection_id=conn.pk)
        SourceCredential.objects.create(
            subject_id=kim.subject_id, connection=conn, key_id=key_id, ciphertext=ciphertext
        )
    work()
    with subject_context(kim.subject_id):
        conn = SourceConnection.objects.get(pk=conn.pk)
        assert {c[0]: c[1] for c in write_settings.fields(habitify)[0].options(conn)}[
            "a"
        ] == "Ruhe"  # from the synced habits
        assert write_settings.store(conn, {"area": "a", "remind": "21:15"}) == []
        tools = Tools(kim.subject_id, ["sleep"])
        assert "error" in tools.run("propose_habit", {"title": "Abends dehnen"})  # area off
        tools = Tools(kim.subject_id, ["habits"])
        assert "error" in tools.run("propose_habit", {"title": "Abends dehnen", "weekdays": [9]})
        assert "error" not in tools.run("propose_habit", {"title": "Abends dehnen", "weekdays": [0, 6]})
        assert tools.proposal["kind"] == "habit" and tools.proposal["weekdays"] == [0, 6]
        assert SourceAction.objects.filter(kind="create_habit").count() == 0

    client = signed_in("kim@example.com")
    totp_for(kim)
    client.post(
        reverse("assistant:settings"),
        {"action": "key", "provider": "anthropic", "api_key": "sk-synthetic-0000000000000000000000000000"},
    )

    def model(api_key, chosen, system, history, tools, on_text, effort=""):
        tools.run("propose_habit", {"title": "Abends dehnen", "weekdays": [0, 6]})
        return providers.Answer(text="Soll ich dir das als Gewohnheit anlegen?")

    monkeypatch.setitem(providers.PROVIDERS, "anthropic", model)
    monkeypatch.setitem(providers.COMPLETERS, "anthropic", lambda *a, **k: '{"add": []}')
    client.post(reverse("assistant:settings"), {"action": "consent", "agree": "on"})
    client.post(reverse("assistant:settings"), {"action": "areas", "area": ["habits"]})
    sent = client.post(reverse("assistant:send"), {"text": "Ich will abends dehnen"}).json()
    with db_role("kindly_worker"):
        service.process_pending()
    reply_id = sent["messages"][-1]["id"]
    assert habitify.server.created == []
    assert client.post(reverse("assistant:confirm", args=[reply_id])).json()["proposal"]["done"]
    assert client.post(reverse("assistant:confirm", args=[reply_id])).status_code == 400  # only once
    worker()
    body = habitify.server.created[0]
    assert body["name"] == "Abends dehnen" and body["type"] == "good"
    assert body["occurrence"] == {"type": "weekDays", "days": [0, 1]}  # Habitify: Sunday 0, Monday 1
    assert body["areaIds"] == ["a"] and body["reminders"] == {"timeTriggers": [{"time": {"hour": 21, "minute": 15}}]}
    with subject_context(kim.subject_id):
        assert SourceAction.objects.get(kind="create_habit").status == "done"
