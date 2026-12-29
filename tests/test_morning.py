"""
The morning analysis (ADR-0172, request, 2026-12-13: "ein Widget, in dem der Assistent Empfehlungen ausspricht, für heute,
die Woche und im Allgemeinen … jeden Morgen kurz nach dem Aufstehen"). With the fake provider of test_assistant: no
request leaves kindly, all people and values are synthetic.
"""

from datetime import datetime, time, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse
from django.utils import timezone

from assistant import morning, providers
from assistant.models import AssistantSettings, Message
from conftest import db_role
from core.rls import subject_context
from health import own
from test_assistant import _with_key, _work, client, fake, sam  # noqa: F401 - fixtures

pytestmark = pytest.mark.django_db
BERLIN = ZoneInfo("Europe/Berlin")
ADVICE = (
    '{"today": [{"title": "Früh ins Bett", "text": "Die letzten Nächte waren kurz."}], '
    '"week": [{"title": "Dreimal gehen", "text": "Je 30 Minuten tun deinem Ruhepuls gut."}], '
    '"general": ["Täglich raus."]}'
)


def _switch_on(client, when="time", at="07:00", horizons=("today", "week", "general")):  # noqa: F811
    return client.post(
        reverse("assistant:settings"),
        {
            "action": "morning",
            "morning": "on",
            "morning_when": when,
            "morning_time": at,
            "morning_horizon": list(horizons),
        },
    )


def _at(hour, minute=0):
    return datetime.combine(timezone.localdate(), time(hour, minute), tzinfo=BERLIN)


def _schedule(monkeypatch, now):
    monkeypatch.setattr(morning, "_local_now", lambda subject_id: now)
    with db_role("kindly_worker"):
        return morning.schedule()


def _latest(user):
    with subject_context(user.subject_id):
        return morning.latest(user.subject_id)


def _row(user):
    with subject_context(user.subject_id):
        return AssistantSettings.for_web().get(subject_id=user.subject_id)


def test_switched_on_and_set_up_in_the_settings(client, sam):  # noqa: F811
    _with_key(client)
    page = _switch_on(client, when="wake", at="25:99", horizons=["today", "nonsense"])
    assert page.status_code == 302 and "switched_on=1" in page["Location"]
    found = morning.config(_row(sam))
    assert found == {"on": True, "when": "wake", "time": "09:00", "horizons": ["today"]}
    html = client.get(page["Location"]).content.decode()
    assert "Morgendliche Analyse" in html and reverse("home:add") in html  # the widget, one click away
    _switch_on(client)  # saved again while on: no offer any more
    assert reverse("home:add") not in client.get(reverse("assistant:settings")).content.decode()


def test_the_assistant_process_sees_only_who_switched_it_on(client, sam, make_user):  # noqa: F811
    _with_key(client)
    with db_role("kindly_worker"):
        assert not AssistantSettings.objects.exists()
    _switch_on(client)
    with db_role("kindly_worker"):
        assert list(AssistantSettings.objects.values_list("subject_id", flat=True)) == [sam.subject_id]


def test_at_a_fixed_time_once_a_morning(client, sam, monkeypatch):  # noqa: F811
    _with_key(client)
    _switch_on(client, at="07:00")
    assert _schedule(monkeypatch, _at(6, 59)) == 0
    assert _schedule(monkeypatch, _at(7, 1)) == 1
    assert _schedule(monkeypatch, _at(7, 2)) == 0  # one is waiting
    with subject_context(sam.subject_id):
        Message.objects.filter(kind="morning").update(status=Message.DONE)
    assert _schedule(monkeypatch, _at(8, 0)) == 0  # once a morning


def test_after_waking_when_the_night_has_come_in(client, sam, monkeypatch):  # noqa: F811
    _with_key(client)
    _switch_on(client, when="wake", at="12:00")
    with subject_context(sam.subject_id):
        own.save(
            SimpleNamespace(user=sam),
            "sleep",
            {"loinc:93832-4": 1.0},
            timezone.localtime().replace(tzinfo=None) - timedelta(days=2),
            warn=False,
        )
    assert _schedule(monkeypatch, _at(9, 0)) == 0  # no night for today yet: waits for the latest time
    with subject_context(sam.subject_id):
        own.save(
            SimpleNamespace(user=sam), "sleep", {"loinc:93832-4": 7.5}, _at(6, 30).replace(tzinfo=None), warn=False
        )
    assert _schedule(monkeypatch, _at(3, 0)) == 0  # never in the night
    assert _schedule(monkeypatch, _at(10, 0)) == 1


def test_the_latest_time_even_without_a_night(client, sam, monkeypatch):  # noqa: F811
    _with_key(client)
    _switch_on(client, when="wake", at="09:30")
    assert _schedule(monkeypatch, _at(9, 31)) == 1


def test_nothing_without_consent_or_when_switched_off(client, sam, monkeypatch):  # noqa: F811
    _with_key(client)
    _switch_on(client)
    client.post(reverse("assistant:settings"), {"action": "consent_withdraw"})
    assert _schedule(monkeypatch, _at(10)) == 0
    client.post(reverse("assistant:settings"), {"action": "consent", "agree": "on"})
    client.post(reverse("assistant:settings"), {"action": "morning", "morning_time": "07:00"})
    assert _schedule(monkeypatch, _at(10)) == 0


def test_the_analysis_lands_in_the_widget_not_in_the_chat(client, sam, fake, monkeypatch):  # noqa: F811
    _with_key(client, areas=["sleep", "vitals", "calendar", "mind"])
    _switch_on(client, at="07:00")
    fake.script = lambda tools, on_text: providers.Answer(text=f"Hier:\n{ADVICE}", sources=[])
    assert _schedule(monkeypatch, _at(7, 30)) == 1
    _work()
    call = fake.calls[-1]
    assert "morning analysis" in call["system"][1] and '"today"' in call["system"][1]
    # an appointment of the coming days gets its button too (request, 2026-12-14: "Für morgen bekomme ich keinen Knopf")
    assert "of the next 7 days altogether" in call["system"][1]
    # its two widgets never repeat each other: the rule, and what they show now (request, 2026-12-14
    assert "Your two widgets never say the same thing" in call["system"][0]
    assert "Data areas the person allowed" in call["system"][1]
    # the assistant itself, as in the chat (ADR-0185): it knows kindly and what the person uses
    assert "The map of kindly" in call["system"][0] and "What this person uses" in call["system"][1]
    assert call["history"][-1]["role"] == "user" and "morning analysis" in call["history"][-1]["content"]
    with subject_context(sam.subject_id):
        message = Message.objects.get(kind="morning")
        assert message.status == Message.DONE and message.error == ""
    week = [{"title": "Dreimal gehen", "text": "Je 30 Minuten tun deinem Ruhepuls gut."}]
    assert _latest(sam)["advice"]["week"] == week
    assert not any(m["text"] == ADVICE for m in client.get(reverse("assistant:state")).json()["messages"])

    client.post(reverse("home:add"), {"type": "advice"})
    widgets = client.get("/api/v1/home/start").json()["widgets"]
    widget = next(w for w in widgets if w["type"] == "advice")
    body = widget["body"]
    assert widget["settings"] == {"horizon": "today"} and widget["title"] == "Empfehlungen für heute"
    assert body["on"] and body["asked"] and body["ready"] and not body["running"]
    assert body["items"] == [
        {"title": "Früh ins Bett", "text": "Die letzten Nächte waren kurz.", "cancel": [], "removed": []}
    ]
    # one horizon per widget (request, 2026-12-13: another one in its settings
    path = f"/api/v1/home/widgets/{widget['id']}/settings"
    client.put(path, {"settings": {"horizon": "general"}}, content_type="application/json")
    widget = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "advice")
    assert widget["title"] == "Empfehlungen allgemein"
    assert widget["body"]["items"] == [
        {"title": "", "text": "Täglich raus.", "cancel": [], "removed": []}
    ]  # a plain sentence: its text


def test_areas_of_the_morning_analysis(client, sam, fake, monkeypatch):  # noqa: F811
    seen = {}

    def script(tools, on_text):
        seen["areas"] = set(tools.areas)
        return providers.Answer(text=ADVICE, sources=[])

    _with_key(client, areas=["sleep", "vitals", "calendar", "mind"])
    _switch_on(client)
    fake.script = script
    _schedule(monkeypatch, _at(8))
    _work()
    # every area the person allowed, as in the chat (ADR-0185; request, 2026-12-14: "kann ruhig Vitalwerte haben")
    from assistant.data import allowed_areas

    chat = set(allowed_areas(["sleep", "vitals", "calendar", "mind"], sam.subject_id))  # what a chat answer reads
    assert seen["areas"] == chat and "vitals" in chat


def test_by_hand_three_times_a_day_and_an_unreadable_answer_keeps_the_last(client, sam, fake):  # noqa: F811
    _with_key(client)
    fake.script = lambda tools, on_text: providers.Answer(text=ADVICE, sources=[])
    assert client.post("/api/v1/home/advice").json() == {"started": True}
    assert client.post("/api/v1/home/advice").json() == {"started": False}  # one is running
    _work()
    fake.script = lambda tools, on_text: providers.Answer(text="Leider keine Idee.", sources=[])
    assert client.post("/api/v1/home/advice").json() == {"started": True}
    _work()
    with subject_context(sam.subject_id):
        assert Message.objects.filter(kind="morning", error="unreadable").count() == 1
    assert _latest(sam)["advice"]["today"] == [{"title": "Früh ins Bett", "text": "Die letzten Nächte waren kurz."}]
    assert client.post("/api/v1/home/advice").json() == {"started": True}
    _work()
    assert client.post("/api/v1/home/advice").json() == {"started": False}  # three a day


def test_without_a_key_nothing_starts(client):  # noqa: F811
    assert client.post("/api/v1/home/advice").json() == {"started": False}


def test_a_second_recommendations_widget_takes_the_next_period(client, sam):  # noqa: F811
    """request, 2026-12-13: "Das Widget für KI-Empfehlungen scheine ich nur einmal einbinden zu können": a second one
    looked exactly like the first."""
    for _n in range(4):
        client.post(reverse("home:add"), {"type": "advice"})
    widgets = [w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "advice"]
    assert sorted(w["settings"]["horizon"] for w in widgets) == ["general", "today", "today", "week"]


def test_removed_appointments_are_kept_in_the_sealed_analysis_and_its_time_stays(client, sam, fake, monkeypatch):  # noqa: F811
    """The button's removals are remembered in the analysis itself (ADR-0182): sealed, and "Stand" does not move."""
    _with_key(client, areas=["sleep", "calendar"])
    _switch_on(client)
    fake.script = lambda tools, on_text: providers.Answer(text=ADVICE, sources=[])
    _schedule(monkeypatch, _at(8))
    _work()
    with subject_context(sam.subject_id):
        before = morning.latest(sam.subject_id)
        assert before["removed"] == {}
        morning.mark_removed(sam.subject_id, [{"ref": "abc123", "title": "Werkstatt", "when": "Mo 02.11. 16:30–18:00"}])
        after = morning.latest(sam.subject_id)
        assert after["removed"] == {"abc123": {"title": "Werkstatt", "when": "Mo 02.11. 16:30–18:00"}}
        assert after["at"] == before["at"]
        assert "Werkstatt" not in str(Message.objects.get(kind="morning").box)
        # what the widgets show goes into the next turn, so the board does not repeat the recommendations
        assert "Recommendations – today: Früh ins Bett" in morning.widgets_now(sam.subject_id)


def test_once_set_up_the_assistant_is_one_tap_away_on_every_page(client, sam):  # noqa: F811
    """ADR-0186: its place in the bar (third), "Assistant" in the head for tablet and desktop, Ctrl/Cmd+K; no
    floating button any more (DR-07), the window docks as a side panel on wider screens."""
    _with_key(client, areas=["sleep"])
    page = client.get(reverse("home")).content.decode()
    bar = page[page.index('<nav class="tabbar"') :]
    bar = bar[: bar.index("</nav>")]
    assert "data-assistant-launch" in bar
    assert (
        'class="button-secondary button-small head-assistant' in page and 'aria-keyshortcuts="Control+K Meta+K"' in page
    )
    assert '<button type="button" hidden class="assistant-button' in page
    from pathlib import Path

    script = (Path(__file__).resolve().parents[1] / "src/static/js/assistant.js").read_text()
    assert "assistant-docked" in script and "e.ctrlKey || e.metaKey" in script
    # the keyboard of a tablet or phone moves the page up: the window follows what is visible (iPad, 2026-12-14)
    assert "window.visualViewport" in script and "is-keyboard" in script
