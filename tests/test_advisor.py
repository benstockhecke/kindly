"""
kindly as the health advisor of an outside time advisor (ADR-0191; request, 2026-12-16: guidance from the morning
analysis and rules, a check of a plan with ok, concerns or veto, short questions, and the person's decision going
into the memory. Synthetic data only.
"""

from datetime import time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import db_role
from core.rls import subject_context

KEY = "sk-synthetic-0000000000000000000000000000"


@pytest.fixture
def person(make_user, totp_for, monkeypatch):
    from assistant import advisor, providers, service
    from test_sharing import signed_in

    user = make_user("tara@example.com")
    client = signed_in("tara@example.com")
    totp_for(user)
    client.post(reverse("assistant:settings"), {"action": "key", "provider": "anthropic", "api_key": KEY})
    client.post(reverse("assistant:settings"), {"action": "consent", "agree": "on"})
    asked = []

    def complete(api_key, model, system, text, max_tokens):
        asked.append((system, text, max_tokens))
        if "Judge each" in system:
            return '{"items": [{"verdict": "veto", "reason": "Heute keine harte Belastung."}]}'
        return "Ja, ein lockerer Lauf passt morgen früh."

    monkeypatch.setitem(providers.COMPLETERS, "anthropic", complete)

    def talk(api_key, model, system, history, tools, on_text, effort=""):
        """kindly's assistant in a conversation with the outside assistant: looks, never acts."""
        asked.append(("talk", system, history, [t["name"] for t in tools.available()]))
        last = history[-1]["content"]
        if "Familie" in last:
            return providers.Answer(text="Familienzeit ist keine Arbeit; mit einer Pause passt es.\nVERDICT: concerns")
        return providers.Answer(text="Ja, ein lockerer Lauf passt morgen früh.")

    monkeypatch.setitem(providers.PROVIDERS, "anthropic", talk)

    def wait(message):  # the assistant process, at once
        with db_role("kindly_worker"):
            service.process_advisor()
        return advisor.unseal(type(message).objects.get(pk=message.pk)).get("text")

    monkeypatch.setattr(advisor, "wait", wait)
    return user, client, asked


def analysis(user, planning: dict) -> None:
    """A finished morning analysis of today with its planning part (assistant/morning.py)."""
    from assistant.crypto import seal
    from assistant.models import Message

    with subject_context(user.subject_id):
        m = Message(subject_id=user.subject_id, role=Message.ASSISTANT, kind="morning", status=Message.DONE, seen=True)
        m.box = seal(
            m, {"advice": {"today": [{"title": "Locker bleiben", "text": "Synthetisch."}]}, "planning": planning}
        )
        m.save()


def test_the_morning_analysis_gives_a_checked_planning_part():
    from assistant.morning import planning

    found = planning(
        '{"today": [], "planning": {"energy": "low", "limits": [{"text": "Kein Intervall", "why": "kurzer Schlaf", '
        '"hard": true, "until": "2026-12-18"}, {"text": "x", "hard": "yes", "until": "bald"}, {"hard": true}], '
        '"wishes": [{"text": "Spaziergang", "minutes": 500, "when": "noon"}], "sleep": {"bed_by": "22:30", "up": "6"}}}'
    )
    assert found == {
        "energy": "low",
        "limits": [
            {"text": "Kein Intervall", "hard": True, "until": "2026-12-18", "why": "kurzer Schlaf"},
            {"text": "x", "hard": False, "until": ""},
        ],
        "wishes": [{"text": "Spaziergang", "minutes": 180, "when": "any"}],
        "sleep": {},  # "6" is no time: no window at all
    }
    assert planning("not json") == {}


@pytest.mark.django_db(databases=["default", "data"])
def test_guidance_and_checks_veto_only_firm_limits_and_the_decision_goes_into_the_memory(person, monkeypatch):
    from assistant import advisor, memory
    from assistant.models import AdvisorLog
    from core import circumstances
    from planner import entry as E
    from planner.models import PlanEntry

    user, client, asked = person
    today = timezone.localdate()
    tomorrow = today + timedelta(days=1)
    analysis(
        user,
        {
            "energy": "low",
            "limits": [{"text": "Heute keine harte Belastung", "hard": True, "until": ""}],
            "wishes": [{"text": "Spaziergang", "minutes": 30, "when": "midday"}],
            "sleep": {"bed_by": "22:30", "up": "06:30"},
        },
    )
    with subject_context(user.subject_id):
        training = PlanEntry(
            subject_id=user.subject_id, kind="activity", day=tomorrow, start=time(7), end=time(8), origin="assistant"
        )
        E.seal(training, "Lauf locker", "", {"details": "5 km"})
        training.save()
        seen = advisor.guidance(user.subject_id)
        assert seen["energy"] == "low" and seen["sleep"] == {"bed_by": "22:30", "up": "06:30"}
        assert [x["text"] for x in seen["limits"]] == ["Heute keine harte Belastung"]
        assert seen["wishes"][0]["text"] == "Spaziergang" and seen["rules"]
        later = advisor.guidance(user.subject_id, tomorrow)
        assert later["limits"] == [] and later["energy"] == "unknown"  # today's analysis says nothing of tomorrow
        assert later["kindly_trainings"] == [{"title": "Lauf locker", "start": "07:00", "end": "08:00"}]

        # the sleep window: a veto by rule, no model needed
        late = advisor.check(
            user.subject_id,
            [{"title": "Call USA", "date": today.isoformat(), "start": "22:00", "end": "23:00", "change": "new"}],
        )
        assert late["result"] == "veto" and "sleep window" in late["items"][0]["reasons"][0]
        early = advisor.check(
            user.subject_id,
            [{"title": "Frühflug", "date": tomorrow.isoformat(), "start": "05:00", "end": "06:00"}],
        )
        assert early["result"] == "veto"

        # a firm limit of the analysis is judged by the model, briefly
        hard = advisor.check(
            user.subject_id,
            [{"title": "Intervalle", "date": today.isoformat(), "start": "17:00", "end": "18:00", "training": True}],
        )
        assert hard["result"] == "veto" and "Heute keine harte Belastung." in hard["items"][0]["reasons"]
        assert asked and asked[-1][2] == 300
        n = len(asked)
        fine = advisor.check(
            user.subject_id, [{"title": "Meeting", "date": tomorrow.isoformat(), "start": "10:00", "end": "11:00"}]
        )
        assert fine["result"] == "ok" and len(asked) == n  # no firm limit that day: no model call

        # a long day: concerns, an overloaded one: veto (with kindly's training: 9 h of appointments, then 10 and 12)
        for start, end in ((time(8), time(12)), (time(12), time(16))):
            e = PlanEntry(subject_id=user.subject_id, kind="other", day=tomorrow, start=start, end=end)
            E.seal(e, "Workshop", "")
            e.save()
        long_day = advisor.check(
            user.subject_id, [{"title": "Abendessen", "date": tomorrow.isoformat(), "start": "18:00", "end": "19:00"}]
        )
        assert long_day["result"] == "concerns" and "long day" in long_day["items"][0]["reasons"][0]
        too_much = advisor.check(
            user.subject_id, [{"title": "Abendtermin", "date": tomorrow.isoformat(), "start": "17:00", "end": "20:00"}]
        )
        assert too_much["result"] == "veto" and "overloaded" in too_much["items"][0]["reasons"][0]

        # cancelling one of kindly's trainings: concerns
        gone = advisor.check(
            user.subject_id,
            [
                {
                    "title": "Lauf locker",
                    "date": tomorrow.isoformat(),
                    "start": "07:00",
                    "end": "08:00",
                    "change": "cancel",
                }
            ],
        )
        assert gone["result"] == "concerns"

        # being ill: a training is vetoed by rule
        monkeypatch.setattr(circumstances, "of", lambda *a, **k: frozenset({circumstances.ILL}))
        ill = advisor.check(
            user.subject_id,
            [{"title": "Kraft", "date": tomorrow.isoformat(), "start": "10:00", "end": "11:00", "training": True}],
        )
        assert ill["result"] == "veto" and "ill" in ill["items"][0]["reasons"][0]
        assert advisor.guidance(user.subject_id, tomorrow)["limits"][0]["hard"] is True

        with pytest.raises(advisor.AdvisorError):
            advisor.check(user.subject_id, [{"title": "x", "date": "morgen"}])

        # the person's decision: against a veto into the memory, following it not
        advisor.decide(user.subject_id, late["check_id"], "overruled", "Kunde nur abends erreichbar")
        advisor.decide(user.subject_id, early["check_id"], "followed")
        kept = [m["text"] for m in memory.entries(user.subject_id)]
        assert len(kept) == 1 and "Call USA" in kept[0] and "Kunde nur abends erreichbar" in kept[0]
        assert AdvisorLog.objects.get(uid=late["check_id"]).decision == "overruled"
        with pytest.raises(advisor.AdvisorError):
            advisor.decide(user.subject_id, "not-an-id", "overruled")

        # a question to kindly's own assistant, which looks at the data but acts on nothing (request, 2026-12-17
        answered = advisor.ask(user.subject_id, "Passt morgen früh ein lockerer Lauf?")
        assert answered["answer"] == "Ja, ein lockerer Lauf passt morgen früh." and answered["conversation_id"]
        _talk, system, history, tools = asked[-1]
        assert "outside AI assistant" in " ".join(system) and "personal assistant writes" in history[-1]["content"]
        assert "get_values" in tools and not [t for t in tools if t.startswith("propose_") or t == "change_entry"]
        assert len(advisor.log_for(user.subject_id)) >= 10

    # the advisor's calls never show in the chat nor hold it up
    shown = client.get(reverse("assistant:state")).json()["messages"]
    assert not [m for m in shown if m["kind"] == "advisor"]


@pytest.mark.django_db(databases=["default", "data"])
def test_questions_are_limited_per_day(person, monkeypatch):
    from assistant import advisor

    user, _client, _asked = person
    analysis(user, {"energy": "high", "limits": [], "wishes": [], "sleep": {}})
    monkeypatch.setitem(advisor.PER_DAY, "ask", 2)
    with subject_context(user.subject_id):
        advisor.ask(user.subject_id, "Erste Frage?")
        advisor.ask(user.subject_id, "Zweite Frage?")
        with pytest.raises(advisor.AdvisorError, match="enough"):
            advisor.ask(user.subject_id, "Dritte Frage?")


@pytest.mark.django_db(databases=["default", "data"])
def test_without_todays_analysis_the_assistant_analyses_first(person, make_user):
    """request, 2026-12-16: "Die Morgenanalyse soll zwingend über den Assistenten laufen": without today's analysis
    kindly starts it and the advisor asks again; nothing is judged by rules alone."""
    from assistant import advisor
    from assistant.models import Message

    user, _client, _asked = person
    with subject_context(user.subject_id):
        with pytest.raises(advisor.Analysing):
            advisor.guidance(user.subject_id)
        started = Message.objects.filter(subject_id=user.subject_id, kind="morning", status=Message.PENDING)
        assert started.count() == 1
        with pytest.raises(advisor.Analysing):  # while it runs: no second one
            advisor.check(user.subject_id, [{"title": "Meeting", "date": timezone.localdate().isoformat()}])
        assert started.count() == 1
    analysis(user, {"energy": "medium", "limits": [], "wishes": [], "sleep": {}})
    with subject_context(user.subject_id):
        assert advisor.guidance(user.subject_id)["energy"] == "medium"

    other = make_user("vera@example.com")  # no assistant set up: plain no
    with subject_context(other.subject_id), pytest.raises(advisor.AdvisorError, match="not set up"):
        advisor.guidance(other.subject_id)


@pytest.mark.django_db(databases=["default", "data"])
def test_both_assistants_exchange_arguments_about_a_veto(person, monkeypatch):
    """request, 2026-12-17: "Antworten soll der Assistent von kindly. Es geht mir darum, dass beide LLMs Argumente
    austauschen können." The outside assistant gives its reasons against a veto; kindly's assistant weighs them in
    a conversation that goes on, and gives its verdict now. A slow reply is fetched later."""
    from assistant import advisor, service

    user, client, asked = person
    analysis(
        user,
        {
            "energy": "medium",
            "limits": [
                {
                    "text": "Montag kein Krafttraining, lieber ein Spaziergang",
                    "why": "wenig Schlaf diese Woche",
                    "hard": False,
                    "until": "",
                }
            ],
            "wishes": [{"text": "Spaziergang am Nachmittag", "minutes": 30, "when": "afternoon"}],
            "sleep": {},
        },
    )
    day = (timezone.localdate() + timedelta(days=1)).isoformat()
    with subject_context(user.subject_id):
        advisor.guidance(user.subject_id)  # what it was told is kept, not only that it asked (2026-12-18)
        advisor.guidance(user.subject_id)  # the same view again: remembered once
        checked = advisor.check(user.subject_id, [{"title": "Fahrt", "date": day, "start": "10:00", "end": "12:00"}])
        first = advisor.ask(user.subject_id, "Warum ist das zu viel?", check_id=checked["check_id"])
        talk = first["conversation_id"]
        argued = advisor.ask(
            user.subject_id, "Der Besuch ist Zeit mit der Familie, keine Arbeit.", talk, checked["check_id"]
        )
    assert argued["verdict"] == "concerns" and argued["check_id"] == checked["check_id"]
    assert "VERDICT" not in argued["answer"] and argued["conversation_id"] == talk
    _talk, _system, history, _tools = asked[-1]
    assert [h["role"] for h in history] == ["user", "assistant", "user"]  # the conversation so far
    assert "kindly's check it is about" in history[0]["content"]

    # a reply that takes longer: "answering", then fetched with get_reply
    monkeypatch.setattr(advisor, "wait", lambda message: None)
    with subject_context(user.subject_id):
        waiting = advisor.ask(user.subject_id, "Und eine Pause am Nachmittag?", talk)
    assert waiting["status"] == "answering" and waiting["conversation_id"] == talk
    with db_role("kindly_worker"):
        service.process_advisor()
    with subject_context(user.subject_id):
        fetched = advisor.reply(user.subject_id, talk)
        with pytest.raises(advisor.AdvisorError):
            advisor.reply(user.subject_id, "unknown")
    assert fetched["answer"] == "Ja, ein lockerer Lauf passt morgen früh."
    # the conversation never shows in the person's chat
    shown = client.get(reverse("assistant:state")).json()["messages"]
    assert not [m for m in shown if m["kind"] == "advisor"]


@pytest.mark.django_db(databases=["default", "data"])
def test_the_assistant_remembers_both_conversations(person):
    """request, 2026-12-18: asked in his chat "Du hast dich vorhin mit meinem Personal Assistant unterhalten, kannst du
    dich daran erinnern?", the assistant said no. It remembers the exchanges with the personal assistant in the
    chat, and the person's chat in a conversation with the personal assistant."""
    from assistant import advisor, service

    user, client, asked = person
    analysis(
        user,
        {
            "energy": "medium",
            "limits": [
                {
                    "text": "Montag kein Krafttraining, lieber ein Spaziergang",
                    "why": "wenig Schlaf diese Woche",
                    "hard": False,
                    "until": "",
                }
            ],
            "wishes": [{"text": "Spaziergang am Nachmittag", "minutes": 30, "when": "afternoon"}],
            "sleep": {},
        },
    )
    day = (timezone.localdate() + timedelta(days=1)).isoformat()
    with subject_context(user.subject_id):
        advisor.guidance(user.subject_id)  # what it was told is kept, not only that it asked (2026-12-18)
        advisor.guidance(user.subject_id)  # the same view again: remembered once
        checked = advisor.check(user.subject_id, [{"title": "Fahrt", "date": day, "start": "10:00", "end": "12:00"}])
        advisor.ask(user.subject_id, "Der Besuch ist Zeit mit der Familie, keine Arbeit.", "", checked["check_id"])

    # the person's chat knows the exchange
    client.post(reverse("assistant:send"), {"text": "Hast du mit meinem Personal Assistant gesprochen?"})
    with db_role("kindly_worker"):
        service.process_pending()
    _talk, system, _history, _tools = [a for a in asked if a[0] == "talk"][-1]
    remembered = system[1]
    assert "personal assistant" in remembered and "Zeit mit der Familie" in remembered
    assert "Familienzeit ist keine Arbeit" in remembered and "Fahrt" in remembered
    assert remembered.count("kein Krafttraining, lieber ein Spaziergang (why: wenig Schlaf diese Woche)") == 1
    assert "Never present a guess as what was said" in remembered  # what is not kept, it says so (2026-12-18)
    assert "Spaziergang am Nachmittag 30 min" in remembered

    # and a new conversation with the personal assistant knows the person's chat and the earlier exchange
    with subject_context(user.subject_id):
        advisor.ask(user.subject_id, "Wie war das noch mit der Fahrt?")
    _talk, system, history, _tools = [a for a in asked if a[0] == "talk"][-1]
    assert "Hast du mit meinem Personal Assistant gesprochen?" in system[1]
    assert "Zeit mit der Familie" in system[1] and len(history) == 1  # earlier ones as memory, not as turns


@pytest.mark.django_db(databases=["default", "data"])
def test_a_client_with_the_old_tool_list_gives_the_ids_in_the_text(person, monkeypatch):
    """Ben's personal assistant, 2026-12-18: claude.ai kept the old list (only "question"), so the check_id stood in
    the text and came back empty. Ids in the text count; something like an id that is none starts a new one. The
    server's version changes with its tools, so a client that keeps the list can see it is old."""
    from assistant import advisor, mcp

    user, _client, _asked = person
    analysis(user, {"energy": "medium", "limits": [], "wishes": [], "sleep": {}})
    day = (timezone.localdate() + timedelta(days=1)).isoformat()
    with subject_context(user.subject_id):
        checked = advisor.check(user.subject_id, [{"title": "Fahrt", "date": day, "start": "10:00", "end": "12:00"}])
        argued = advisor.ask(user.subject_id, f"Zu check_id {checked['check_id']}: Familie, keine Arbeit.")
        assert argued["check_id"] == checked["check_id"] and argued["verdict"] == "concerns"
        again = advisor.ask(user.subject_id, f"conversation_id: {argued['conversation_id']} Und danach?")
        assert again["conversation_id"] == argued["conversation_id"]
        fresh = advisor.ask(
            user.subject_id, "conversation_id " + "a" * 32 + " und 00000000-0000-0000-0000-000000000000?"
        )
        assert fresh["conversation_id"] != "a" * 32 and "check_id" not in fresh

    before = mcp.tools_version()
    monkeypatch.setattr(mcp, "TOOLS", [*mcp.TOOLS, {"name": "new_tool"}])
    assert mcp.tools_version() != before


@pytest.mark.django_db(databases=["default", "data"])
def test_with_the_old_tool_list_the_id_in_the_text_fetches_an_open_reply(person, monkeypatch):
    """Without get_reply (claude.ai kept the old list, 2026-12-18): naming the conversation in the text gives the
    reply still open instead of a new question; once given, the next message is a new turn again."""
    from assistant import advisor, service
    from assistant.models import Message

    user, _client, _asked = person
    real_wait = advisor.wait
    monkeypatch.setattr(advisor, "wait", lambda message: None)
    with subject_context(user.subject_id):
        waiting = advisor.ask(user.subject_id, "Passt morgen ein Lauf?")
    talk = waiting["conversation_id"]
    assert waiting["status"] == "answering"
    with db_role("kindly_worker"):
        service.process_advisor()
    with subject_context(user.subject_id):
        questions = Message.objects.filter(subject_id=user.subject_id, kind="advisor", role="user").count()
        fetched = advisor.ask(user.subject_id, f"conversation_id {talk}")
        assert fetched["answer"] == "Ja, ein lockerer Lauf passt morgen früh." and fetched["note"]
        assert Message.objects.filter(subject_id=user.subject_id, kind="advisor", role="user").count() == questions
    monkeypatch.setattr(advisor, "wait", real_wait)
    with subject_context(user.subject_id):
        turn = advisor.ask(user.subject_id, f"conversation_id {talk}: Und übermorgen?")
    assert turn["conversation_id"] == talk and "note" not in turn


@pytest.mark.django_db(databases=["default", "data"])
def test_a_decision_to_drop_kindlys_own_training_is_carried_out_in_its_calendar(person, monkeypatch):
    """Ben's personal assistant, 2026-12-18: kindly advised to drop its own training, the person followed it and the
    decision was reported, yet the training stayed in kindly's calendar and in get_guidance. Now kindly's assistant
    takes it out with its ways at once and says so; a decision against the advice changes nothing."""
    from assistant import advisor, providers
    from assistant.models import Message
    from planner import entry as E
    from planner.models import PlanEntry

    user, client, asked = person
    client.post(reverse("assistant:settings"), {"action": "areas", "area": ["calendar"]})
    client.post(reverse("assistant:settings"), {"action": "calendars", "cal_write": ["kindly"]})
    analysis(user, {"energy": "low", "limits": [], "wishes": [], "sleep": {}})
    monday = timezone.localdate() + timedelta(days=3)
    with subject_context(user.subject_id):
        training = PlanEntry(
            subject_id=user.subject_id,
            kind="activity",
            day=monday,
            start=time(6, 15),
            end=time(7, 15),
            origin="assistant",
        )
        E.seal(training, "Ganzkörpertraining", "", {"details": "", "ways": [15, 15]})
        training.save()
        ref = E.ref(training)
    calls = []

    def talk(api_key, model, system, history, tools, on_text, effort=""):
        names = [t["name"] for t in tools.available()]
        calls.append(names)
        assert "propose_appointment" not in names and "mark_appointment" not in names  # nothing new from here
        if "follow your advice" in history[-1]["content"]:
            done = tools.run("propose_removal", {"refs": [ref]})
            return providers.Answer(text=f"Entfernt: {done['done']}.")
        return providers.Answer(text="Nichts zu ändern.")

    monkeypatch.setitem(providers.PROVIDERS, "anthropic", talk)
    item = {"title": "Ganzkörper", "date": monday.isoformat(), "start": "06:15", "end": "07:15", "change": "cancel"}
    with subject_context(user.subject_id):
        kept = advisor.check(user.subject_id, [item])
        assert advisor.decide(user.subject_id, kept["check_id"], "overruled") == {"stored": True}
        assert advisor.guidance(user.subject_id, monday)["kindly_trainings"]  # against the advice: it stays
        assert not calls

        dropped = advisor.check(user.subject_id, [item])
        said = advisor.decide(user.subject_id, dropped["check_id"], "followed", "Training entfällt")
        assert said["stored"] and said["kindly"]["changed_in_kindly_calendar"][0].startswith("Entfernt")
        assert "removed from the calendar" in said["kindly"]["answer"]
        assert advisor.guidance(user.subject_id, monday)["kindly_trainings"] == []  # no longer listed
        assert not PlanEntry.objects.filter(pk=training.pk, status="planned").exists()
        told = Message.objects.filter(kind="calendar").first()
        assert told is not None  # the person sees it in the chat too
