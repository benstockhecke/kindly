"""
The assistant's questions and its own widget (ADR-0176, request, 2026-12-13: "Fragen … die man einfach beantworten kann
mit Klick auf Buttons, oder der Eingabe von Text/Zahlen"; "ein Widget, welches er dynamisch füllen kann"). With the
fake provider of test_assistant: nothing leaves kindly, all synthetic.
"""

import pytest
from django.urls import reverse

from assistant import providers
from test_assistant import _with_key, _work, client, fake, sam  # noqa: F401 - fixtures

pytestmark = pytest.mark.django_db


def _chat(client, text, reply_to=""):  # noqa: F811
    return client.post("/api/v1/assistant/chat", {"text": text, "reply_to": reply_to}, content_type="application/json")


def test_a_question_with_answers_to_tap_and_the_answer_goes_as_a_message(client, sam, fake):  # noqa: F811
    _with_key(client)

    def script(tools, on_text):
        assert "error" in tools.run("ask_person", {"question": "Wie?", "answer": "choice", "options": ["nur eine"]})
        tools.run(
            "ask_person", {"question": "Wie hast du geschlafen?", "answer": "choice", "options": ["Gut", "Schlecht"]}
        )
        assert "error" in tools.run("ask_person", {"question": "Noch eine?", "answer": "text"})  # one per turn
        return providers.Answer(text="Erzähl mal: wie hast du geschlafen?", sources=[])

    fake.script = script
    assert _chat(client, "Mir geht es nicht so gut").status_code == 200
    _work()
    chat = client.get("/api/v1/assistant/chat").json()
    asked = chat["messages"][-1]
    assert asked["ask"] == {
        "question": "Wie hast du geschlafen?",
        "answer": "choice",
        "options": ["Gut", "Schlecht"],
        "unit": "",
        "answered": "",
    }
    fake.script = lambda tools, on_text: providers.Answer(text="Danke.", sources=[])
    sent = _chat(client, "Schlecht", asked["id"]).json()
    assert sent["error"] == "" and sent["messages"][0]["text"] == "Schlecht"
    chat = client.get("/api/v1/assistant/chat").json()
    assert next(m for m in chat["messages"] if m["id"] == asked["id"])["ask"]["answered"] == "Schlecht"
    # the chat window of the pages shows the same
    state = client.get(reverse("assistant:state")).json()
    assert next(m for m in state["messages"] if m["id"] == asked["id"])["ask"]["answered"] == "Schlecht"


def test_the_assistant_combines_blocks_on_its_widget_and_reads_them_back(client, sam, fake):  # noqa: F811
    """request, 2026-12-13: "auch Werte abzufragen (quasi wie die Schnelleingabe). Allgemein soll er alle Möglichkeiten
    haben und auch Dinge kombinieren können."""
    _with_key(client, areas=["sleep", "body", "vitals"])
    seen = {}

    def script(tools, on_text):
        seen["set"] = tools.run(
            "set_board",
            {
                "title": "Für heute",
                "until": "2999-01-01T20:00",
                "blocks": [
                    {"type": "card", "title": "Yoga ausfallen lassen", "text": "Dein Ruhepuls ist erhöht."},
                    {"type": "value", "code": "loinc:93832-4"},
                    {"type": "entry", "entry": "body"},
                    {"type": "entry", "entry": "loinc:29463-7", "keep": True},
                    {"type": "ask", "question": "Wie fühlst du dich?", "answer": "choice", "options": ["Gut", "Matt"]},
                    {"type": "link", "label": "Zum Plan", "path": "/plan/"},
                    {"type": "link", "label": "Böse", "path": "https://evil.example/"},
                    {"type": "value", "code": "kindly:mood.unknown"},
                ],
            },
        )
        seen["get"] = tools.run("get_board", {})
        return providers.Answer(text="Ich habe dir etwas auf die Startseite gelegt.", sources=[])

    fake.script = script
    _chat(client, "Was ist heute wichtig?")
    _work()
    assert seen["set"]["left out"] == ["block 7: not a page of kindly", "block 8: unknown value, or not allowed"]
    assert seen["get"] == {"board": None}  # within the same answer it is not stored yet

    client.post(reverse("home:add"), {"type": "assistant_board"})
    widget = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "assistant_board")
    body = widget["body"]
    assert widget["title"] == "Für heute" and body["until"].startswith("2999-01-01T20:00")
    kinds = [b["type"] for b in body["blocks"]]
    assert kinds == ["card", "value", "entry", "entry", "ask", "link"]
    assert body["blocks"][1]["body"]["kind"] == "value"  # the sleep with its chart, as the value widget shows it
    assert [f["code"] for f in body["blocks"][2]["body"]["fields"]] == ["loinc:29463-7", "loinc:41982-0"]
    assert body["blocks"][3]["body"]["entry"] == "loinc:29463-7"
    assert body["blocks"][5] == {"type": "link", "label": "Zum Plan", "href": "/plan/"}
    # never in the chat itself
    assert all(m["kind"] != "board" for m in client.get("/api/v1/assistant/chat").json()["messages"])

    fake.script = lambda tools, on_text: providers.Answer(text="Danke.", sources=[])
    _chat(client, "Matt", f"{body['id']}:4")
    body = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "assistant_board")["body"]
    assert body["blocks"][4]["answered"] == "Matt"

    # an entry asks for today's value once: no date field, and it goes when saved; one to keep stays
    # (request, 2026-12-14: "soll der Eingabeteil, den ich gespeichert habe, entfernt werden")
    assert [(b["index"], b["once"]) for b in body["blocks"] if b["type"] == "entry"] == [(2, True), (3, False)]
    for index in (2, 3):
        sent = client.post(
            "/api/v1/home/entry",
            {"entry": "loinc:29463-7", "values": {"loinc:29463-7": "81,4"}, "board": f"{body['id']}:{index}"},
            content_type="application/json",
        )
        assert sent.json()["saved"]
    body = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "assistant_board")["body"]
    assert [b["index"] for b in body["blocks"] if b["type"] == "entry"] == [3]
    assert next(b for b in body["blocks"] if b["type"] == "ask")["answered"] == "Matt"

    # the next answer can read what is there and change a part
    def again(tools, on_text):
        seen["again"] = tools.run("get_board", {})
        return providers.Answer(text="Gesehen.", sources=[])

    fake.script = again
    _chat(client, "Was steht auf meinem Widget?")
    _work()
    assert [b["type"] for b in seen["again"]["blocks"]] == kinds and seen["again"]["answers"] == {
        "4": "Matt",
        "2": "81,4",
        "3": "81,4",
    }  # the assistant sees what was entered


def test_a_widget_whose_time_is_over_is_taken_down(client, sam, fake):  # noqa: F811
    _with_key(client)
    fake.script = lambda tools, on_text: (
        tools.run("set_board", {"until": "2000-01-01T08:00", "blocks": [{"type": "text", "text": "Vorbei"}]}),
        providers.Answer(text="ok", sources=[]),
    )[1]
    _chat(client, "Leg etwas ab")
    _work()
    client.post(reverse("home:add"), {"type": "assistant_board"})
    body = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "assistant_board")["body"]
    assert body["blocks"] == []


def test_the_chat_widget_needs_the_second_factor(client, make_user):  # noqa: F811
    from django.test import Client

    from conftest import login

    make_user("plain@example.com")
    plain = Client()
    login(plain, "plain@example.com")
    assert plain.get("/api/v1/assistant/chat").status_code == 403


def test_the_assistant_knows_the_start_page_of_the_last_three_days(client, sam, fake):  # noqa: F811
    """ADR-0180 (request, 2026-12-14: "ein Bewusstsein und ein Gedächtnis (ca. 3 Tage) für den Inhalt der
    Übersichtsseite"): one picture per day, its own output always, a value only with its area."""
    from datetime import timedelta

    from django.utils import timezone

    from assistant import overview
    from assistant.models import Message
    from core.rls import subject_context

    sid = sam.subject_id
    # without an assistant set up nothing is kept
    assert client.get("/api/v1/home/start").status_code == 200
    with subject_context(sid):
        assert not Message.objects.filter(subject_id=sid, kind="overview").exists()
    _with_key(client, areas=["sleep"])
    assert client.get("/api/v1/home/start").status_code == 200
    assert client.get("/api/v1/home/start").status_code == 200  # the same day: the same picture, not a second
    with subject_context(sid):  # (a request ends the context: every look at the table in one of its own)
        assert Message.objects.filter(subject_id=sid, kind="overview").count() == 1

        widgets = [
            {
                "type": "advice",
                "name": "Empfehlungen",
                "title": "Empfehlungen für heute",
                "lines": ["Krafttraining heute ausfallen lassen: Ein ruhiger Tag."],
                "domains": [],
            },
            {
                "type": "value",
                "name": "Ein Wert",
                "title": "Schlafdauer",
                "lines": ["Schlafdauer: 7 h 12 min, in deinem üblichen Bereich."],
                "domains": ["sleep"],
            },
            {
                "type": "value",
                "name": "Ein Wert",
                "title": "Ruhepuls",
                "lines": ["Ruhepuls: 62, über deinem üblichen Bereich."],
                "domains": ["vitals"],
            },
            {"type": "trends", "name": "Trends", "title": "Trends", "lines": [], "domains": []},
        ]
        said = {"text": "Mehrere deiner Werte liegen außerhalb.", "codes": [{"sleep"}, {"vitals"}]}
        assert overview.remember(sid, said, widgets)
        assert not overview.remember(sid, said, widgets)  # unchanged
        text = overview.for_prompt(sid, {"sleep"})
        assert "Krafttraining heute ausfallen lassen" in text and "7 h 12 min" in text
        assert "Ruhepuls" not in text and "Mehrere deiner Werte" not in text  # the area is not allowed
        assert "3. Ein Wert" in text and "4. Trends (read with get_analyses)" in text
        both = overview.for_prompt(sid, {"sleep", "vitals"})
        assert "Ruhepuls: 62" in both and "Statement of the day: Mehrere deiner Werte" in both

        # yesterday is remembered by what was said; after three days a picture goes
        row = Message.objects.get(subject_id=sid, kind="overview")
        Message.objects.filter(pk=row.pk).update(created_at=timezone.now() - timedelta(days=1))
        newer = [{**widgets[0], "lines": ["Heute wieder locker gehen: Du bist fieberfrei."]}, widgets[3]]
        assert overview.remember(sid, None, newer)
        text = overview.for_prompt(sid, {"sleep"})
        assert text.index("Heute wieder locker gehen") < text.index("Krafttraining heute ausfallen lassen")
        assert text.count("Trends") == 1  # of an earlier day only what was said
        Message.objects.filter(pk=row.pk).update(created_at=timezone.now() - timedelta(days=3))
        overview.remember(sid, None, [])
        assert not Message.objects.filter(pk=row.pk).exists()
        assert overview.remember(sid, None, newer)

        with_board = Message.objects.filter(subject_id=sid, kind="overview").count()
    assert with_board == 1

    # the picture reaches the model with the turn, and is no message of the chat
    fake.script = lambda tools, on_text: providers.Answer(text="Ruh dich aus.", sources=[])
    assert _chat(client, "Soll ich heute trainieren?").status_code == 200
    _work()
    turn = fake.calls[-1]
    assert "Heute wieder locker gehen" in turn["system"][1] and "Übersicht" in turn["system"][1]
    assert all("locker gehen" not in str(m["content"]) for m in turn["history"])
    chat = client.get("/api/v1/assistant/chat").json()
    assert [m["text"] for m in chat["messages"]] == ["Soll ich heute trainieren?", "Ruh dich aus."]


def test_the_assistant_knows_itself_kindly_and_what_the_person_uses(client, sam, fake):  # noqa: F811
    """ADR-0181 (request, 2026-12-14: "vollumfänglich über (seine) und die Fähigkeiten von kindly, sowie die aktiven
    Themen, Funktionen und Datenquellen sowie Integrationen informiert (sofern Information freigegeben)")."""
    from assistant import abilities
    from core import profile
    from core.modules import MODULES
    from core.rls import subject_context
    from sources.models import SourceConnection

    # a new function says which area it belongs to (one from a definition file may be missing: then only counted)
    assert {k for k, m in MODULES.items() if m.source == "code"} <= set(abilities.NEEDS)
    general = abilities.general("de")
    for word in ("Morgenanalyse", "Menü", "Datenquellen", "Garmin", "Zyklus", "Schlaf", "/settings/"):
        assert word in general or word == "Morgenanalyse", word
    assert "You cannot" in general and "morning analysis" in general

    sid = sam.subject_id
    with subject_context(sid):
        mine = profile.load(sid)
        mine.modules = ["sleep", "cycle", "analysis", "alcohol"]
        mine.save()
        SourceConnection.objects.create(subject_id=sid, source="garmin", status="active")
        SourceConnection.objects.create(subject_id=sid, source="fddb", status="active")
        text = abilities.of_person(sid, None, ["sleep"], "de")
        functions = next(line for line in text.splitlines() if line.startswith("- Functions"))
        assert str(MODULES["sleep"].name) in functions and str(MODULES["analysis"].name) in functions
        # the cycle and alcohol say something about the person: only counted without their area
        assert str(MODULES["cycle"].name) not in functions and "2 more" in functions
        sources = next(line for line in text.splitlines() if line.startswith("- Data sources"))
        assert "Garmin" in sources and "fddb" not in sources and "1 more" in sources
        assert str(MODULES["cycle"].name) in abilities.of_person(sid, None, ["sleep", "women"], "de")

    _with_key(client, areas=["sleep"])
    fake.script = lambda tools, on_text: providers.Answer(text="Unter Einstellungen, Menü.", sources=[])
    assert _chat(client, "Wo stelle ich das Menü um?").status_code == 200
    _work()
    turn = fake.calls[-1]
    assert "The map of kindly" in turn["system"][0] and "What this person uses" in turn["system"][1]


def test_what_goes_along_with_an_answer_is_condensed(client, sam, fake):  # noqa: F811
    """ADR-0183 (request, 2026-12-14: "Nach ca. x Tagen soll das Wissen des Assistenten komprimiert werden"): entries of
    the memory older than 14 days go as one profile, the chat before the last messages as one summary; the entries
    stay, and nothing in the profile outlives its entry."""
    from datetime import timedelta

    from django.utils import timezone

    from assistant import digest, memory
    from assistant.models import Memory, Message
    from core.rls import subject_context

    sid = sam.subject_id
    _with_key(client, areas=["sleep"])
    with subject_context(sid):
        old = memory.add(sid, "Schläft seit Jahren schlecht.")
        pinned = memory.add(sid, "Verträgt kein Ibuprofen.")
        memory.pin(sid, str(pinned.uid), True)
        fresh = memory.add(sid, "Hat diese Woche eine Erkältung.")
        Memory.objects.filter(pk__in=[old.pk, pinned.pk]).update(created_at=timezone.now() - timedelta(days=20))

        # before anything is condensed: everything word for word, as before
        assert digest.memory_for_prompt(sid) == ("", memory.in_use(sid))

    fake.script = lambda tools, on_text: providers.Answer(text="Gern.", sources=[])
    for n in range(9):  # 18 messages: more than the last ten, so the earlier ones are folded
        assert _chat(client, f"Frage {n}").status_code == 200
        _work()
    with subject_context(sid):
        profile, entries = digest.memory_for_prompt(sid)
        assert profile.startswith("Profil:") and str(old.uid) in digest.profile(sid)["ids"]
        assert sorted(e["text"] for e in entries) == ["Hat diese Woche eine Erkältung.", "Verträgt kein Ibuprofen."]
        sent = next(c for c in fake.completed if c["system"] == digest.PROFILE_PROMPT)
        assert "Schläft seit Jahren schlecht." in sent["text"] and "Ibuprofen" not in sent["text"]
        assert digest.recap(sid)["text"].startswith("Zusammenfassung:")
        assert digest.search(sid, "schlecht Jahren")[0]["text"] == "Schläft seit Jahren schlecht."

    assert _chat(client, "Und jetzt?").status_code == 200
    _work()
    turn = fake.calls[-1]
    assert "Profil: schläft" in turn["system"][1] and "Schläft seit Jahren schlecht." not in turn["system"][1]
    assert "Verträgt kein Ibuprofen." in turn["system"][1] and "Zusammenfassung:" in turn["system"][1]
    assert len(turn["history"]) <= digest.RECENT + digest.FOLD_AT + 1 and turn["history"][0]["role"] == "user"
    assert "search_memory" in turn["tools"]

    # neither shows in the chat; the settings show the profile, and the person corrects it
    chat = client.get("/api/v1/assistant/chat").json()["messages"]
    assert all("Zusammenfassung" not in m["text"] and "Profil:" not in m["text"] for m in chat)
    page = client.get(reverse("assistant:settings")).content.decode()
    assert "Profil: schläft seit Jahren schlecht" in page
    client.post(reverse("assistant:settings"), {"action": "profile_change", "text": "Schläft schlecht."})
    with subject_context(sid):
        assert digest.profile(sid)["text"] == "Schläft schlecht."
        # the entry behind the profile is deleted: the profile goes with it
        memory.change(sid, str(old.uid), "")
        assert digest.profile(sid) == {}
        assert Message.objects.filter(subject_id=sid, kind="recap").count() == 1
        assert fresh.pk


def test_a_value_from_a_data_source_is_shown_not_offered_for_entering(client, sam, fake):  # noqa: F811
    """request, 2026-12-17: "Getrunken" came from Garmin, yet the widget offered it for entering by hand."""
    from test_pro_roles import observe

    _with_key(client, areas=["sleep", "body", "vitals", "nutrition"])
    observe(sam, "loinc:29463-7", {1: 80.0}, source="garmin")  # synthetic: a scale that sends the weight
    seen = {}

    def script(tools, on_text):
        seen["set"] = tools.run(
            "set_board",
            {"title": "Heute", "blocks": [{"type": "entry", "entry": "loinc:29463-7", "keep": True}]},
        )
        return providers.Answer(text="Ok.", sources=[])

    fake.script = script
    _chat(client, "Was ist heute wichtig?")
    _work()
    assert "comes from one of the person's data sources" in str(seen["set"]), seen["set"]


def test_the_widget_stays_until_the_assistant_changes_it_and_checks_are_noted(sam):  # noqa: F811
    """request, 2026-12-17: the interval is an option for the assistant: "es muss nicht zwanghaft neu gebaut werden,
    aber der Assistent sollte in dem Intervall einmal prüfen". Nothing expires by itself; keep_board notes a check."""
    from datetime import timedelta
    from types import SimpleNamespace

    from django.utils import timezone

    from assistant import rhythm
    from assistant.models import Message
    from assistant.service import put_board
    from assistant.views import board_of
    from core.rls import subject_context

    sid = sam.subject_id
    card = {"type": "card", "title": "Ruhig angehen", "text": "Synthetisch."}
    with subject_context(sid):
        put_board(sid, SimpleNamespace(board={"title": "Erst", "blocks": [card], "until": ""}))
        Message.objects.filter(subject_id=sid, kind="board").update(created_at=timezone.now() - timedelta(days=2))
        assert board_of(sid)["title"] == "Erst"  # still there: only the assistant changes it
        before = rhythm.looked(sid)
        put_board(sid, SimpleNamespace(board=None, board_kept=True))  # looked, still fits
        assert board_of(sid)["title"] == "Erst"
        assert rhythm.looked(sid) > before + timedelta(days=1)
        put_board(sid, SimpleNamespace(board={"title": "Neu", "blocks": [card], "until": ""}))
        assert board_of(sid)["title"] == "Neu"


def test_the_person_sets_every_how_many_hours_the_assistant_looks_at_its_widget(client, sam, fake):  # noqa: F811
    """request, 2026-12-17: "jede Stunde, alle paar Stunden". The setting reaches the assistant; during the day, after
    the morning analysis and before 22:00, kindly starts a quiet check when it is due; the check keeps the widget
    or builds it anew, and never shows in the chat."""
    from datetime import timedelta
    from types import SimpleNamespace

    from django.utils import timezone

    from assistant import morning, rhythm
    from assistant.crypto import seal
    from assistant.models import Message
    from assistant.service import put_board
    from assistant.views import board_of
    from conftest import db_role
    from core.rls import subject_context
    from home import widgets as W

    _with_key(client)
    client.post(reverse("assistant:settings"), {"action": "morning", "morning": "on", "morning_when": "wake"})
    sid = sam.subject_id
    client.post(reverse("home:add"), {"type": "assistant_board"})
    wid = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "assistant_board")["id"]
    put = client.put(
        f"/api/v1/home/widgets/{wid}/settings", {"settings": {"renew": 3}}, content_type="application/json"
    )
    assert put.status_code == 200
    shown = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["id"] == wid)
    assert shown["settings"] == {"renew": 3}
    assert W.BOARD_RENEW == rhythm.HOURS
    card = {"type": "card", "title": "Ruhig angehen", "text": "Synthetisch."}
    noon = morning._local_now(sid).replace(hour=12, minute=0)
    with subject_context(sid):
        assert rhythm.board_hours(sid) == 3
        assert not rhythm.due(sid, noon)  # no widget yet: nothing to look at
        put_board(sid, SimpleNamespace(board={"title": "Erst", "blocks": [card], "until": ""}))
        Message.objects.filter(subject_id=sid, kind="board").update(created_at=noon - timedelta(hours=4))
        assert not rhythm.due(sid, noon)  # the day starts with the morning analysis
        done = Message(subject_id=sid, role=Message.ASSISTANT, kind="morning", status=Message.DONE, seen=True)
        done.box = seal(done, {"advice": {}})
        done.save()
        Message.objects.filter(pk=done.pk).update(created_at=noon.replace(hour=7))
        assert rhythm.due(sid, noon)
        assert not rhythm.due(sid, noon.replace(hour=22, minute=30))  # not in the night
        Message.objects.filter(subject_id=sid, kind="board").update(created_at=noon - timedelta(hours=2))
        assert not rhythm.due(sid, noon)  # looked two hours ago
        # now, as the assistant process sees it
        Message.objects.filter(subject_id=sid, kind="board").update(created_at=timezone.now() - timedelta(hours=4))
        Message.objects.filter(pk=done.pk).update(created_at=timezone.now() - timedelta(minutes=1))
    now = morning._local_now(sid)
    if now.time() < rhythm.EVENING and now.date() == (now - timedelta(minutes=1)).date():  # not across midnight
        with db_role("kindly_worker"):
            assert rhythm.schedule() == 1

        def script(tools, on_text):
            tools.run("keep_board", {})
            return providers.Answer(text="", sources=[])

        fake.script = script
        _work()
        with subject_context(sid):
            check = Message.objects.get(subject_id=sid, kind=rhythm.CHECK)
            assert check.status == Message.DONE
            assert board_of(sid)["title"] == "Erst"
            assert timezone.now() - rhythm.looked(sid) < timedelta(minutes=1)  # the check is noted
        assert all(m["kind"] != rhythm.CHECK for m in client.get("/api/v1/assistant/chat").json()["messages"])
    # the settings page of the assistant keeps the rhythm
    client.post(reverse("assistant:settings"), {"action": "morning", "morning_when": "wake"})
    with subject_context(sid):
        assert rhythm.board_hours(sid) == 3
