"""
Habitify (ADR-0092) against a synthetic Habitify server (httpx.MockTransport).
"""

from datetime import timedelta

import httpx
import pytest
from django.urls import reverse
from django.utils import timezone

from core.rls import subject_context
from sources import crypto, registry
from sources.habitify.adapter import HabitifyAdapter
from sources.models import SourceConnection, SourceCredential
from test_sharing import signed_in
from test_sync import records, work

pytestmark = pytest.mark.django_db
KEY = "synthetic-habitify-key"


class Server:
    def __init__(self):
        self.requests = []

    def handle(self, request):
        self.requests.append(request)
        assert request.headers["X-API-Key"] == KEY
        path = request.url.path.removeprefix("/v2")
        if path == "/habits":
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "h1",
                            "name": "Meditieren",
                            "type": "good",
                            "isArchived": False,
                            "description": "private",
                            "goals": [{"periodicity": "daily", "value": 10, "unit": "min", "isActive": True}],
                            "areas": [{"id": "a", "name": "Ruhe"}],
                        },
                        {"id": "h2", "name": "Kein Zucker", "type": "bad", "isArchived": False, "goals": []},
                    ],
                    "pagination": {"total": 2, "limit": 100, "offset": 0},
                },
            )
        if path == "/habits/journal":
            day = request.url.params["date"]
            odd = int(day[-2:]) % 2
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "h1",
                            "name": "Meditieren",
                            "status": "completed" if odd else "failed",
                            "type": "good",
                            "currentStreak": {"length": 3, "unit": "day"},
                            "progress": {"current": 10, "target": 10, "unit": "min", "periodicity": "daily"},
                        },
                        {"id": "h2", "name": "Kein Zucker", "status": "skipped", "type": "bad"},
                    ]
                },
            )
        return httpx.Response(404)


@pytest.fixture
def habitify():
    server = Server()
    adapter = HabitifyAdapter(transport=httpx.MockTransport(server.handle), sleep=lambda s: None)
    adapter.server = server
    original = registry.get("habitify")
    registry.register(adapter)
    yield adapter
    registry.register(original)


@pytest.fixture
def kim(make_user):
    from conftest import TEST_MODULES

    return make_user("kim@example.com", modules=(*TEST_MODULES, "habits"))


def test_habits_and_days_become_a_page_values_and_the_assistants_view(habitify, kim):
    from assistant.data import Tools
    from health.models import Observation
    from health.series import per_day

    with subject_context(kim.subject_id):
        conn = SourceConnection.objects.create(subject_id=kim.subject_id, source="habitify", initial_depth_days=7)
        key_id, ciphertext = crypto.encrypt({"api_key": KEY}, subject_id=kim.subject_id, connection_id=conn.pk)
        SourceCredential.objects.create(
            subject_id=kim.subject_id, connection=conn, key_id=key_id, ciphertext=ciphertext
        )
    work()
    work(kim)
    habits = records(kim, "habits")
    assert set(habits) == {"h1", "h2"} and "private" not in repr(habits["h1"].payload)
    assert habits["h1"].payload["goal"] == {"periodicity": "daily", "value": 10, "unit": "min"}
    today = timezone.localdate()
    assert f"{today.isoformat()}|h1" in records(kim, "journal")
    with subject_context(kim.subject_id):
        rows = list(
            Observation.objects.filter(concept__code__startswith="kindly:habits.").values(
                "concept_id", "day", "value", "source", "provenance"
            )
        )
    daily = per_day(rows)
    yesterday = today - timedelta(days=1)
    assert daily["kindly:habits.due"][yesterday][0] == 1  # the skipped one is not due
    assert daily.get("kindly:habits.kept", {}).get(yesterday, (0,))[0] == (1 if yesterday.day % 2 else 0)

    client = signed_in("kim@example.com")
    assert '"frame": "habits"' in client.get(reverse("health:habits")).content.decode()  # the app's page
    shown = client.get("/api/v1/health/habits").json()
    assert {h["name"] for h in shown["habits"]} >= {"Meditieren", "Kein Zucker"} and len(shown["days"]) == 7
    states = {cell["status"] for h in shown["habits"] for cell in h["days"]}
    assert {"completed", "failed"} <= states and shown["connect"] == reverse("sources:detail", args=["habitify"])

    with subject_context(kim.subject_id):
        assert "error" in Tools(kim.subject_id, ["sleep"]).run("get_habits", {"days": 7})
        seen = Tools(kim.subject_id, ["habits"]).run("get_habits", {"days": 7})
    meditate = next(h for h in seen["habits"] if h["habit"] == "Meditieren")
    assert meditate["streak_days"] == 3 and set(meditate["days"].values()) <= {"kept", "missed", "not due"}
    assert next(h for h in seen["habits"] if h["habit"] == "Kein Zucker")["kept_percent_30_days"] is None
