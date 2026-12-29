"""
Writing kindly's calendar into Google and Outlook calendars (ADR-0140), against synthetic servers: the consent,
the worker's token exchange, what is written, changed and deleted, an event deleted there, a withdrawn access,
and the file for any calendar app. All data synthetic.
"""

import base64
import json
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from conftest import calendar_week, db_role, source_page
from core.rls import subject_context
from planner import mirror
from planner.models import PlanEntry
from sources import registry
from sources.models import SourceConnection, SourceCredential
from test_sources_ui import reauthenticate
from test_sync import work

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def plain(title: str) -> str:
    """A title as kindly has it, without the prefix it carries there (request, 2026-12-17."""
    return title.removeprefix("kindly: ")


def id_token(sub):
    part = base64.urlsafe_b64encode(json.dumps({"sub": sub}).encode()).decode().rstrip("=")
    return f"e30.{part}.sig"


class Server:
    """Token endpoint and calendar interface of one provider."""

    def __init__(self, kind):
        self.kind, self.codes, self.refreshes = kind, [], 0
        self.calendars, self.events, self.deleted, self.refuse_refresh = [], {}, [], False
        self.made, self.appointments = [], {}
        self.more_calendars = []  # further calendars of the person's, e.g. one read only
        self.next = 0

    @property
    def _ical(self):
        return "iCalUId" if self.kind == "microsoft" else "iCalUID"

    def _new(self, prefix):
        self.next += 1
        return f"{prefix}{self.next}"

    def handle(self, request):
        url, method = request.url, request.method
        if url.path.endswith("/token"):
            form = parse_qs(request.content.decode())
            assert form["client_secret"] == ["synthetic-secret"]
            if form["grant_type"] == ["authorization_code"]:
                self.codes.append(form["code"][0])
                return httpx.Response(
                    200,
                    json={
                        "access_token": "a1",
                        "refresh_token": "r1",
                        "expires_in": 3600,
                        "id_token": id_token("account-1"),
                    },
                )
            self.refreshes += 1
            if self.refuse_refresh:
                return httpx.Response(400, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": f"a{self.refreshes + 1}", "expires_in": 3600})
        assert request.headers["Authorization"].startswith("Bearer a")
        body = json.loads(request.content) if request.content else None
        path = url.path
        if self.kind == "microsoft" and method == "GET" and path.endswith("/me/calendars"):  # ADR-0170
            own = [
                {"id": f"cal{i}", "name": "kindly", "canEdit": True}
                for i in range(1, self.next + 1)
                if f"cal{i}" in {c.get("id") for c in self.made}
            ]
            return httpx.Response(
                200,
                json={
                    "value": [
                        *own,
                        {"id": "private", "name": "Privat", "canEdit": True, "isDefaultCalendar": True},
                        {"id": "holidays", "name": "Feiertage", "canEdit": False},
                        *self.more_calendars,
                    ]
                },
            )
        if self.kind == "microsoft" and method == "GET" and path.endswith("/calendarView"):
            calendar = path.split("/")[-2]
            shown = [{"id": k, **v} for k, v in self.events.items() if v.get("_calendar") == calendar]
            shown += self.appointments.get(calendar, [])
            return httpx.Response(200, json={"value": shown})
        if method == "POST" and path.endswith(("/calendars", "/me/calendars")):
            self.calendars.append(body)
            made = {"id": self._new("cal")}
            self.made.append(made)
            return httpx.Response(200, json=made)
        if method == "POST" and path.endswith("/events"):
            calendar = path.split("/")[-2]
            if calendar not in [f"cal{i}" for i in range(1, self.next + 1)] + ["private"]:
                return httpx.Response(404)
            event_id = self._new("ev")
            self.events[event_id] = {**body, "_calendar": calendar}
            return httpx.Response(200, json={"id": event_id, self._ical: f"uid-{event_id}"})
        event_id = path.rsplit("/", 1)[-1]
        for calendar, shown in self.appointments.items():  # an appointment of the person's own (ADR-0182)
            if method == "DELETE" and any(a["id"] == event_id for a in shown):
                self.appointments[calendar] = [a for a in shown if a["id"] != event_id]
                self.deleted.append(event_id)
                return httpx.Response(204)
        if event_id not in self.events:
            return httpx.Response(404)
        if method == "GET":  # one event: its iCal UID (request, 2026-12-17
            return httpx.Response(200, json={"id": event_id, self._ical: f"uid-{event_id}"})
        if method == "DELETE":
            self.deleted.append(event_id)
            del self.events[event_id]
            return httpx.Response(204)
        self.events[event_id] = {**body, "_calendar": self.events[event_id].get("_calendar")}
        return httpx.Response(200, json={"id": event_id})


@pytest.fixture
def google():
    from sources.gcal_write.adapter import GoogleWriterAdapter

    server = Server("google")
    original = registry.get("gcal_write")
    registry.register(GoogleWriterAdapter(transport=httpx.MockTransport(server.handle), sleep=lambda s: None))
    with override_settings(KINDLY_GOOGLE_CLIENT_SECRET="synthetic-secret"):
        yield server
    registry.register(original)


@pytest.fixture
def outlook():
    from sources.outlook_write.adapter import MicrosoftWriterAdapter

    server = Server("microsoft")
    clock = {"now": 1_000_000.0}
    original = registry.get("outlook_write")
    adapter = MicrosoftWriterAdapter(
        transport=httpx.MockTransport(server.handle), sleep=lambda s: None, clock=lambda: clock["now"]
    )
    registry.register(adapter)
    server.clock = clock
    with override_settings(KINDLY_MICROSOFT_CLIENT_SECRET="synthetic-secret"):
        yield server
    registry.register(original)


@pytest.fixture
def ben(client, make_user):
    from conftest import TEST_MODULES, login

    user = make_user("ben@example.com", modules=(*TEST_MODULES, "plan"))
    login(client, "ben@example.com")
    reauthenticate(client)
    return user


def connect(client, source):
    response = client.post(reverse("sources:connect", args=[source]), {})
    assert response.status_code == 302
    query = parse_qs(urlparse(response.url).query)
    client.get(reverse("sources:oauth_return", args=[source]), {"code": "synthetic-code", "state": query["state"][0]})
    work()
    return query


def push():
    with db_role("kindly_worker"):
        for conn_id, subject_id in list(mirror.due()):
            mirror.push(conn_id, subject_id)


def add(client, user, **fields):
    data = {
        "action": "add",
        "title": "Lauftraining",
        "day": (timezone.localdate() + timedelta(days=1)).isoformat(),
        "start": "18:00",
        "end": "19:00",
        "kind": "activity",
        **fields,
    }
    response = client.post(reverse("planner:week"), data)
    assert response.status_code == 302, response.status_code
    with subject_context(user.subject_id):
        return PlanEntry.objects.order_by("-created_at").first()


def connection(user, source):
    with subject_context(user.subject_id):
        return SourceConnection.objects.get(source=source)


def test_google_writes_only_what_the_person_made_or_accepted(client, ben, google):
    page = client.get(reverse("sources:connect", args=["gcal_write"]))
    assert "https://accounts.google.com" in page["Content-Security-Policy"]
    from conftest import source_question

    words = source_question(client, "gcal_write", "connect")["text"]
    assert "„kindly“" in words or "“kindly”" in words
    query = connect(client, "gcal_write")
    assert query["scope"] == ["openid https://www.googleapis.com/auth/calendar.app.created"]
    assert query["access_type"] == ["offline"]
    conn = connection(ben, "gcal_write")
    assert conn.status == "active" and google.codes == ["synthetic-code"]
    with subject_context(ben.subject_id), db_role("kindly_worker"):
        cred = SourceCredential.objects.get(connection=conn)
        assert b"r1" not in bytes(cred.ciphertext)  # encrypted

    run = add(client, ben)
    add(client, ben, title="Wochenruhe", start="", end="", weekly="on", kind="rest")
    with subject_context(ben.subject_id):
        suggested = PlanEntry(
            subject_id=ben.subject_id,
            day=timezone.localdate() + timedelta(days=2),
            status="suggested",
            origin="professional",
        )
        from planner import entry as E

        E.seal(suggested, "Vorschlag", "geheim")
        suggested.save()
    push()
    assert google.calendars == [{"summary": "kindly", "timeZone": "Europe/Berlin"}]
    titles = {plain(e["summary"]): e for e in google.events.values()}
    assert set(titles) == {"Lauftraining", "Wochenruhe"}  # the suggestion waits
    training = titles["Lauftraining"]
    assert training["start"] == {"dateTime": f"{run.day.isoformat()}T18:00:00", "timeZone": "Europe/Berlin"}
    assert "geheim" not in json.dumps(google.events)  # never the note
    rest = titles["Wochenruhe"]
    assert rest["recurrence"] == ["RRULE:FREQ=WEEKLY"] and "date" in rest["start"]

    before = dict(google.events)
    push()  # nothing changed: nothing sent
    assert google.events == before and google.deleted == []

    # changed in kindly: changed there; accepted: written; deleted: deleted there
    client.post(
        reverse("planner:week"),
        {
            "action": "edit",
            "uid": run.uid,
            "title": "Intervalle",
            "day": run.day.isoformat(),
            "start": "18:30",
            "end": "19:30",
            "kind": "activity",
        },
    )
    client.post(reverse("planner:week"), {"action": "accept", "uid": suggested.uid})
    push()
    assert {plain(e["summary"]) for e in google.events.values()} == {"Intervalle", "Wochenruhe", "Vorschlag"}
    client.post(reverse("planner:week"), {"action": "delete", "uid": run.uid})
    push()
    assert {plain(e["summary"]) for e in google.events.values()} == {"Wochenruhe", "Vorschlag"} and len(
        google.deleted
    ) == 1

    page = source_page(client, "gcal_write")
    assert "2 Einträge stehen im Kalender" in page and "Datenarten" not in page
    assert '"connected": true' in calendar_week(client)  # the page says: also in the calendar "kindly" there


def test_deleted_there_stays_away_until_changed_here(client, ben, google):
    connect(client, "gcal_write")
    run = add(client, ben)
    push()
    google.events.clear()  # the person deleted it in Google
    add(client, ben, title="Yoga")  # another change marks the connection due
    push()
    assert {plain(e["summary"]) for e in google.events.values()} == {"Yoga"}  # the deleted one is not written again
    client.post(
        reverse("planner:week"),
        {
            "action": "edit",
            "uid": run.uid,
            "title": "Lauftraining lang",
            "day": run.day.isoformat(),
            "start": "18:00",
            "end": "20:00",
            "kind": "activity",
        },
    )
    push()
    assert "Lauftraining lang" not in {plain(e["summary"]) for e in google.events.values()}  # marked gone: respected


def test_outlook_refreshes_the_token_and_a_withdrawn_access_needs_attention(client, ben, outlook):
    query = connect(client, "outlook_write")
    assert query["scope"] == ["openid offline_access https://graph.microsoft.com/Calendars.ReadWrite"]
    add(client, ben, weekly="on")
    push()
    event = next(iter(outlook.events.values()))
    assert event["subject"] == "kindly: Lauftraining" and event["isAllDay"] is False
    assert event["recurrence"]["pattern"]["daysOfWeek"] == [
        ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")[
            (timezone.localdate() + timedelta(days=1)).weekday()
        ]
    ]
    assert outlook.refreshes == 0

    outlook.clock["now"] += 7200  # the access token expired: refreshed before use
    add(client, ben, title="Physio", start="", end="")
    push()
    assert outlook.refreshes == 1
    allday = next(e for e in outlook.events.values() if plain(e["subject"]) == "Physio")
    assert allday["isAllDay"] is True and allday["start"]["dateTime"].endswith("T00:00:00")

    outlook.clock["now"] += 7200
    outlook.refuse_refresh = True  # withdrawn in the Microsoft account
    add(client, ben, title="Massage")
    push()
    assert connection(ben, "outlook_write").status == "needs_attention"
    assert "Massage" not in {plain(e["subject"]) for e in outlook.events.values()}


def test_an_entry_as_a_file_for_any_calendar_app(client, ben):
    run = add(client, ben, weekly="on", note="nur hier", day=timezone.localdate().isoformat())  # this week, any day
    response = client.get(reverse("planner:ics", args=[run.uid]))
    assert response["Content-Type"].startswith("text/calendar")
    text = response.content.decode()
    assert "SUMMARY:Lauftraining" in text and "RRULE:FREQ=WEEKLY" in text
    assert "TZID=Europe/Berlin" in text and "BEGIN:VTIMEZONE" in text
    assert "nur hier" not in text
    assert reverse("planner:ics", args=[run.uid]) in calendar_week(client)


def test_not_connected_nothing_is_marked(client, ben):
    add(client, ben)
    with db_role("kindly_worker"):
        assert list(mirror.due()) == []


def test_outlook_writes_into_a_chosen_calendar_with_reminder_and_reads_only_when_switched_on(client, ben, outlook):
    """ADR-0170: the person's own calendar instead of kindly's, a reminder, "free"; reading through Graph only
    after switching it on, without kindly's own entries."""
    from planner import external
    from sources import write_settings
    from sources.models import RawRecord, SyncState

    connect(client, "outlook_write")
    entry = add(client, ben)
    push()
    first = next(k for k, v in outlook.events.items() if plain(v["subject"]) == "Lauftraining")
    assert outlook.events[first]["_calendar"] == "cal1" and outlook.events[first]["isReminderOn"] is False
    conn = connection(ben, "outlook_write")
    assert conn.options["calendars"] == [["private", "Privat"]]  # writable ones, not kindly's own
    with subject_context(ben.subject_id):
        assert not SyncState.objects.filter(connection=conn).exists()  # nothing read before switching it on
        choices = {c[0]: c[1] for c in write_settings.fields(registry.get("outlook_write"))[0].options(conn)}
        assert set(choices) == {"", "private"}
        assert (
            write_settings.store(conn, {"calendar": "private", "reminder": "30", "show_as": "free", "read": True}) == []
        )
    push()
    assert first in outlook.deleted  # left the old calendar
    moved = next(v for v in outlook.events.values() if plain(v["subject"]) == "Lauftraining")
    assert moved["_calendar"] == "private" and moved["showAs"] == "free"
    assert moved["isReminderOn"] is True and moved["reminderMinutesBeforeStart"] == 30

    day = timezone.localdate() + timedelta(days=1)
    outlook.appointments["private"] = [
        {
            "id": "dentist",
            "subject": "Zahnarzt",
            "start": {"dateTime": f"{day}T08:00:00.0000000", "timeZone": "UTC"},
            "end": {"dateTime": f"{day}T09:00:00.0000000", "timeZone": "UTC"},
            "isAllDay": False,
            "showAs": "busy",
            "type": "singleInstance",
        }
    ]
    work()
    with subject_context(ben.subject_id):
        assert set(RawRecord.objects.filter(source="outlook_write").values_list("source_key", flat=True)) >= {"dentist"}
        found = external.appointments(ben.subject_id, day, day)
        assert [a["title"] for a in found] == ["Zahnarzt"]  # kindly's own "Lauftraining" is not an appointment
        from datetime import UTC, datetime

        assert found[0]["start"] == datetime.fromisoformat(f"{day}T08:00:00").replace(tzinfo=UTC) and found[0]["busy"]
        assert external.connected(ben.subject_id)

    # back to kindly's own calendar: the main calendar and that one are read; what the person put there
    # counts, what kindly wrote does not
    outlook.appointments["cal1"] = [
        {
            "id": "yoga",
            "subject": "Yoga",
            "start": {"dateTime": f"{day}T17:00:00.0000000", "timeZone": "UTC"},
            "end": {"dateTime": f"{day}T18:00:00.0000000", "timeZone": "UTC"},
            "isAllDay": False,
            "showAs": "busy",
            "type": "singleInstance",
        }
    ]
    with subject_context(ben.subject_id):
        conn = connection(ben, "outlook_write")
        assert write_settings.store(conn, {"calendar": ""}) == []
    push()
    work()
    with subject_context(ben.subject_id):
        found = external.appointments(ben.subject_id, day, day)
        assert sorted(a["title"] for a in found) == ["Yoga", "Zahnarzt"]

    # request, 2026-12-13: which Outlook calendars are read, shared ones too; then only those
    outlook.appointments["holidays"] = [
        {
            "id": "xmas",
            "subject": "Feiertag",
            "start": {"dateTime": f"{day}T00:00:00.0000000", "timeZone": "UTC"},
            "end": {"dateTime": f"{day}T23:00:00.0000000", "timeZone": "UTC"},
            "isAllDay": False,
            "showAs": "free",
            "type": "singleInstance",
        }
    ]
    with subject_context(ben.subject_id):
        conn = connection(ben, "outlook_write")
        assert ["holidays", "Feiertage"] in conn.options["readable"]  # read only, so not to write into
        assert ["holidays", "Feiertage"] not in conn.options["calendars"]
        assert write_settings.store(conn, {"read_calendars": ["holidays"]}) == []
        assert write_settings.store(conn, {"read_calendars": ["nowhere"]}) == ["Diese Kalender lesen"]
    push()
    work()
    with subject_context(ben.subject_id):
        found = external.appointments(ben.subject_id, day, day)
        assert [(a["title"], a["calendar"]) for a in found] == [("Feiertag", "Feiertage")]
    assert entry is not None


def test_outlook_is_one_entry_with_two_ways(client, ben, outlook):
    """request, 2026-12-12: "Ich hätte da jetzt zwei Optionen vermutet, Graph und iCal": the iCal page offers the
    Microsoft account; that connection is listed once it exists."""
    from conftest import source_question

    def cards():
        found = client.get("/api/v1/sources").json()
        return [c["source"] for c in found["connected"] + found["available"]]

    assert "outlook" in cards() and "outlook_write" not in cards()
    text = source_question(client, "outlook", "connect")["text"]
    assert reverse("sources:connect", args=["outlook_write"]) in text and "iCal" in text
    connect(client, "outlook_write")
    assert "outlook_write" in cards()
    assert (
        reverse("sources:connect", args=["outlook_write"]) not in source_question(client, "outlook", "connect")["text"]
    )


def test_a_tile_names_the_way_in_a_source_really_needs(client, ben, outlook):
    """request, 2026-12-13: weather and demo said "with a personal key", though neither asks for one."""
    found = client.get("/api/v1/sources").json()
    way = {c["source"]: c["lines"][0] for c in found["available"]}
    assert way["weather"] == way["demo"] == "Ohne Konto"
    assert way["todoist"] == way["kachelmann"] == "Mit persönlichem Schlüssel"
    assert way["polar"] == way["fddb"] == "Mit deiner Anmeldung beim Anbieter"
    assert way["gcal"] == "Mit der geheimen Kalenderadresse"
    assert way["outlook"] == "Mit deinem Microsoft-Konto oder der geheimen Kalenderadresse"
    assert way["apple_health"] == "Per Datei-Upload"


def test_the_garmin_page_has_a_guide(client, ben):
    """request, 2026-12-12: a short guide on the connect page (ADR-0171); real screenshots follow from Ben, no
    drawn ones ("wirken simuliert")."""
    from conftest import source_question

    text = source_question(client, "garmin", "connect")["text"]
    assert "connect.garmin.com/app/settings/personalApiToken" in text and "So geht" in text
    assert "step-picture" not in text


def test_a_recommendation_takes_its_appointment_and_the_ways_out_of_the_calendar(client, ben, outlook, monkeypatch):
    """ADR-0182 (request, 2026-12-14: "einen Button, mit dem ich den Kalendereintrag (und An- und Abfahrt dazu) aus dem
    Kalender entfernen kann"): only what the analysis named, only from a calendar kindly may write, gone here at
    once and there with the next run of the worker."""
    from assistant import morning
    from planner import external
    from sources import write_settings

    connect(client, "outlook_write")
    push()
    with subject_context(ben.subject_id):
        conn = connection(ben, "outlook_write")
        assert write_settings.store(conn, {"read": True, "read_calendars": ["private", "holidays"]}) == []
    day = timezone.localdate()

    def event(key, title, hour):
        return {
            "id": key,
            "subject": title,
            "start": {"dateTime": f"{day}T{hour:02d}:00:00.0000000", "timeZone": "UTC"},
            "end": {"dateTime": f"{day}T{hour + 1:02d}:00:00.0000000", "timeZone": "UTC"},
            "isAllDay": False,
            "showAs": "busy",
            "type": "singleInstance",
        }

    outlook.appointments["private"] = [
        event("to", "Anfahrt", 15),
        event("gym", "Krafttraining", 16),
        event("doc", "Arzt", 9),
        event("yoga", "Yoga", 18),
    ]
    outlook.appointments["holidays"] = [event("fair", "Stadtfest", 12)]
    push()
    work()
    with subject_context(ben.subject_id):
        found = {a["title"]: a for a in external.appointments(ben.subject_id, day, day)}
    assert found["Krafttraining"]["removable"] and not found["Stadtfest"]["removable"]  # a calendar read only
    refs = {title: a["ref"] for title, a in found.items()}

    # the analysis names the appointment and the way there; anything else in its answer is dropped
    item = morning._item(
        {
            "title": "Training ausfallen lassen",
            "text": "Krank.",
            "appointments": [refs["Krafttraining"], refs["Anfahrt"], 7, "x"],
        },
        __import__("re").compile("$^"),
    )
    assert item["appointments"] == [refs["Krafttraining"], refs["Anfahrt"]]
    advice = {"today": [item, {"title": "Fest", "text": "Schön.", "appointments": [refs["Stadtfest"]]}]}
    done = {}
    monkeypatch.setattr(morning, "latest", lambda subject_id: {"advice": advice, "at": timezone.now(), "removed": done})
    monkeypatch.setattr(
        morning, "mark_removed", lambda subject_id, entries: done.update({e["ref"]: e for e in entries})
    )
    client.post(reverse("home:add"), {"type": "advice"})

    def shown():
        widget = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "advice")
        return [[c["title"] for c in i["cancel"]] for i in widget["body"]["items"]]

    assert shown() == [["Krafttraining", "Anfahrt"], []]

    def remove(*titles):
        return client.post(
            "/api/v1/home/advice/remove", {"refs": [refs[t] for t in titles]}, content_type="application/json"
        ).json()

    assert not remove("Arzt")["saved"] and not remove("Stadtfest")["saved"]  # not named, or not kindly's to delete
    assert outlook.deleted == [] or set(outlook.deleted).isdisjoint({"doc", "fair", "gym", "to"})
    assert remove("Krafttraining", "Anfahrt")["saved"]
    assert shown() == [[], []]
    # what was removed stays with the recommendation: the app shows it as done (request, 2026-12-14
    widget = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "advice")
    assert [c["title"] for c in widget["body"]["items"][0]["removed"]] == ["Krafttraining", "Anfahrt"]
    assert widget["body"]["items"][1]["removed"] == []
    # and the assistant remembers when the person did what (request, 2026-12-14
    from assistant import memory

    with subject_context(ben.subject_id):
        kept = [m["text"] for m in memory.entries(ben.subject_id)]
    assert len(kept) == 1 and "Der Empfehlung „Training ausfallen lassen“ gefolgt" in kept[0]
    assert "Krafttraining (" in kept[0] and "Anfahrt (" in kept[0]
    with subject_context(ben.subject_id):
        assert sorted(a["title"] for a in external.appointments(ben.subject_id, day, day)) == [
            "Arzt",
            "Stadtfest",
            "Yoga",
        ]
    push()
    assert {"gym", "to"} <= set(outlook.deleted) and "doc" not in outlook.deleted
    work()
    with subject_context(ben.subject_id):
        assert sorted(a["title"] for a in external.appointments(ben.subject_id, day, day)) == [
            "Arzt",
            "Stadtfest",
            "Yoga",
        ]
        assert connection(ben, "outlook_write").options["remove"] == []

    # a card of the assistant's own widget offers the same button (request, 2026-12-14: "Training pausieren")
    from assistant.crypto import seal
    from assistant.models import Message

    with subject_context(ben.subject_id):
        board = Message(subject_id=ben.subject_id, role=Message.ASSISTANT, kind="board", status=Message.DONE)
        card = {"type": "card", "title": "Training pausieren", "text": "Husten.", "appointments": [refs["Yoga"]]}
        board.box = seal(board, {"board": {"title": "Erkältung", "blocks": [card], "until": ""}})
        board.save()
        from assistant.views import _settings_or_new

        _settings_or_new(ben.subject_id)
    client.post(reverse("home:add"), {"type": "assistant_board"})

    def cards():
        widget = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "assistant_board")
        return widget["body"]["blocks"][0]

    assert [c["title"] for c in cards()["cancel"]] == ["Yoga"]
    assert remove("Yoga")["saved"]
    assert cards()["cancel"] == [] and [c["title"] for c in cards()["removed"]] == ["Yoga"]
    push()
    assert "yoga" in outlook.deleted


def test_the_ways_there_and_back_go_with_the_appointment():
    """request, 2026-12-15: "Beim Löschen von Kalendereinträgen wurden mehrere An- und Abfahrten nicht mitgelöscht": the
    assistant names the appointment, kindly adds the ways around it. A way is a title with an arrow that adjoins the
    appointment and names its place, or whose way there and way back name the same place. All synthetic."""
    from datetime import datetime, timedelta

    from planner import external

    day = datetime(2026, 12, 15, tzinfo=timezone.get_current_timezone())

    def at(title, start, end, location="", removable=True):
        h0, m0 = start
        h1, m1 = end
        return {
            "ref": title,
            "title": title,
            "location": location,
            "removable": removable,
            "start": day + timedelta(hours=h0, minutes=m0),
            "end": day + timedelta(hours=h1, minutes=m1),
        }

    near = [
        at("Zuhause -> Studio", (5, 45), (6, 15)),
        at("Krafttraining", (6, 15), (7, 30)),
        at("Studio -> Zuhause", (7, 30), (8, 0)),
        at("Duschen & Fertigmachen", (8, 0), (8, 30)),
        at("Zuhause -> Kino", (18, 40), (19, 0)),
        at("Kino", (19, 0), (20, 0)),
        at("Kino -> Zuhause", (20, 0), (20, 20)),
        at("Kurs", (8, 0), (15, 40), location="Synthetischer Kursort"),
        at("Kurs -> Zuhause", (15, 40), (16, 20)),
        at("Büro -> Zuhause", (16, 0), (16, 30)),  # another place: stays
        at("Zuhause -> Kino", (2, 0), (2, 30)),  # far too early: stays
        at("Kino -> Zuhause (fremd)", (20, 0), (20, 20), removable=False),  # not kindly's to delete: stays
    ]
    by = {a["title"]: a for a in near}

    def ways(title):
        return sorted(w["title"] for w in external.ways(by[title], near))

    assert ways("Krafttraining") == ["Studio -> Zuhause", "Zuhause -> Studio"]  # there and back name one place
    assert ways("Kino") == ["Kino -> Zuhause", "Zuhause -> Kino"]  # the place is the appointment's title
    assert ways("Kurs") == ["Kurs -> Zuhause"]
    assert ways("Duschen & Fertigmachen") == []  # no way names it
    assert ways("Zuhause -> Studio") == []  # a way has no ways


def test_the_assistant_offers_to_delete_an_appointment_and_the_person_confirms_or_cancels_in_the_chat(
    client, ben, outlook, monkeypatch, totp_for
):
    """request, 2026-12-15: "ich will, dass der Assistent mir anbietet den Termin zu löschen und ich das quasi im chat via
    eingebetteten button bestätigen oder abbrechen kann." Only removable appointments, their ways go along."""
    from assistant import providers, service
    from planner import external
    from sources import write_settings

    connect(client, "outlook_write")
    push()
    with subject_context(ben.subject_id):
        assert (
            write_settings.store(connection(ben, "outlook_write"), {"read": True, "read_calendars": ["private"]}) == []
        )
    day = timezone.localdate()

    def event(key, title, hour):
        return {
            "id": key,
            "subject": title,
            "start": {"dateTime": f"{day}T{hour:02d}:00:00.0000000", "timeZone": "UTC"},
            "end": {"dateTime": f"{day}T{hour + 1:02d}:00:00.0000000", "timeZone": "UTC"},
            "isAllDay": False,
            "showAs": "busy",
            "type": "singleInstance",
        }

    outlook.appointments["private"] = [
        event("to", "Zuhause -> Gym", 15),
        event("gym", "Krafttraining Gym", 16),
        event("yoga", "Yoga", 18),
    ]
    push()
    work()
    with subject_context(ben.subject_id):
        refs = {a["title"]: a["ref"] for a in external.appointments(ben.subject_id, day, day)}

    totp_for(ben)
    client.post(
        reverse("assistant:settings"),
        {"action": "key", "provider": "anthropic", "api_key": "sk-synthetic-0000000000000000000000000000"},
    )
    seen = []

    def model(api_key, chosen, system, history, tools, on_text, effort=""):
        seen.append((chosen, effort))
        assert tools.run("propose_removal", {"refs": ["nope"]})["error"]
        tools.run("propose_removal", {"refs": [refs[history[-1]["content"]]]})
        return providers.Answer(text="Soll ich ihn löschen?")

    monkeypatch.setitem(providers.PROVIDERS, "anthropic", model)
    monkeypatch.setitem(providers.COMPLETERS, "anthropic", lambda *a, **k: '{"add": []}')
    client.post(reverse("assistant:settings"), {"action": "consent", "agree": "on"})
    client.post(
        reverse("assistant:settings"),
        {"action": "areas", "area": ["calendar"], "model": "claude-haiku-5-5", "effort": "low"},
    )
    client.post(
        reverse("assistant:settings"),
        {"action": "calendars", "cal_read": ["outlook_write:Privat"], "cal_write": ["outlook_write:Privat"]},
    )

    def ask(text):
        sent = client.post(reverse("assistant:send"), {"text": text}).json()
        with db_role("kindly_worker"):
            service.process_pending()
        return sent["messages"][-1]["id"]

    # cancelled: nothing happens, and it can no longer be confirmed
    no = ask("Yoga")
    shown = client.get(reverse("assistant:message", args=[no])).json()["proposal"]
    assert shown["kind"] == "remove" and "Yoga" in shown["label"] and not shown["declined"]
    assert client.post(reverse("assistant:decline", args=[no])).json()["proposal"]["declined"]
    assert client.post(reverse("assistant:confirm", args=[no])).status_code == 400

    # confirmed: the training and its way there are gone
    yes = ask("Krafttraining Gym")
    shown = client.get(reverse("assistant:message", args=[yes])).json()["proposal"]
    assert "Krafttraining" in shown["label"] and "Zuhause -> Gym" in shown["label"]
    assert client.post(reverse("assistant:confirm", args=[yes])).json()["proposal"]["done"]
    with subject_context(ben.subject_id):
        assert [a["title"] for a in external.appointments(ben.subject_id, day, day)] == ["Yoga"]
    assert seen[0] == ("claude-haiku-5-5", "low")  # the model and depth of thought the person chose


def test_the_assistant_knows_each_calendar_and_puts_a_training_alongside_one_in_planung(
    client, ben, outlook, monkeypatch, totp_for
):
    """ADR-0189: "schaue, wann in dem Kalender 'Planung' der Termin hinterlegt ist, und trage zum selben
    Zeitpunkt in den Kalender 'kindly' einen entsprechenden Termin ein" was refused (no calendar names, 07:00 to 21:00
    only). The assistant sees each appointment's calendar, only those the person lets it read, writes only where they
    let it, and never more than kindly itself may."""
    from datetime import timedelta

    from assistant.calendars import known
    from assistant.data import Tools
    from planner import external
    from planner.entry import text
    from planner.models import PlanEntry
    from sources import write_settings

    outlook.more_calendars = [{"id": "planung", "name": "Planung", "canEdit": False}]
    connect(client, "outlook_write")
    push()
    with subject_context(ben.subject_id):
        assert (
            write_settings.store(
                connection(ben, "outlook_write"), {"read": True, "read_calendars": ["private", "planung"]}
            )
            == []
        )
    day = timezone.localdate() + timedelta(days=1)

    def event(key, title, start, end):
        return {
            "id": key,
            "subject": title,
            "start": {"dateTime": f"{day}T{start}:00.0000000", "timeZone": "UTC"},
            "end": {"dateTime": f"{day}T{end}:00.0000000", "timeZone": "UTC"},
            "isAllDay": False,
            "showAs": "busy",
            "type": "singleInstance",
        }

    outlook.appointments["planung"] = [event("plan", "Ganzkörpertraining", "05:15", "06:15")]  # 06:15 here
    outlook.appointments["private"] = [event("dentist", "Zahnarzt", "09:00", "10:00")]
    push()
    work()
    with subject_context(ben.subject_id):
        ceiling = {c["key"]: (c["name"], c["read"], c["write"]) for c in known(ben.subject_id)}
        planned = next(a for a in external.appointments(ben.subject_id, day, day) if a["calendar_name"] == "Planung")
    assert ceiling["outlook_write:Planung"] == ("Planung", True, False)  # kindly may not change it there
    assert ceiling["outlook_write:Privat"] == ("Privat", True, True)
    assert ceiling["kindly"][0] == "kindly" and ceiling["kindly"][2]

    totp_for(ben)
    client.post(reverse("assistant:settings"), {"action": "areas", "area": ["calendar"]})
    page = client.get(reverse("assistant:settings")).content.decode()
    assert 'name="cal_read" value="outlook_write:Planung"' in page
    assert 'name="cal_write" value="outlook_write:Planung"' not in page  # kindly may not write there
    # more than kindly may is not stored: no writing in Planung
    client.post(
        reverse("assistant:settings"),
        {
            "action": "calendars",
            "cal_read": ["outlook_write:Planung"],
            "cal_write": ["kindly", "outlook_write:Planung"],
        },
    )
    with subject_context(ben.subject_id):
        from assistant.models import AssistantSettings

        assert AssistantSettings.for_web().get().calendars == {
            "read": ["outlook_write:Planung"],
            "write": ["kindly"],
            "auto": False,
        }
        tools = Tools(ben.subject_id, ["calendar"])
        seen = tools.run("get_calendar", {"start": day.isoformat(), "days": 1})
        entries = seen["days"][0]["entries"]
        assert [(e["title"], e["calendar"], e["time"]) for e in entries] == [
            ("Ganzkörpertraining", "Planung", "06:15–07:15")
        ]  # the dentist in Privat is not readable for it
        assert seen["new_entries_go_to"] == "kindly" and not entries[0]["removable"]
        assert {c["calendar"]: c["you_may"] for c in seen["calendars"]} == {
            "kindly": "read and add entries",
            "Planung": "read",
        }
        wanted = {
            "title": "Ganzkörpertraining (Training)",
            "date": day.isoformat(),
            "start": "06:15",
            "end": "07:15",
        }
        assert "overlaps" in tools.run("propose_appointment", wanted)["error"]  # without alongside it is a clash
        assert "alongside" in tools.run("propose_appointment", {**wanted, "alongside": ["nope"]})["error"]
        assert "shown" in tools.run("propose_appointment", {**wanted, "alongside": [planned["ref"]]})
        assert tools.proposal["label"].endswith("(" + f"{day:%d.%m.}" + ", 06:15–07:15) – kindly")
        assert "error" in Tools(ben.subject_id, ["calendar"]).run("propose_removal", {"refs": [planned["ref"]]})

    # without the right to add entries the assistant cannot offer one
    client.post(reverse("assistant:settings"), {"action": "calendars", "cal_read": ["outlook_write:Planung"]})
    with subject_context(ben.subject_id):
        refused = Tools(ben.subject_id, ["calendar"]).run(
            "propose_appointment", {**wanted, "alongside": [planned["ref"]]}
        )
        assert "settings" in refused["error"]
        assert not PlanEntry.objects.exists()

    # with it, the person confirms in the chat and the entry lands at 06:15
    from assistant import providers, service

    client.post(
        reverse("assistant:settings"),
        {"action": "calendars", "cal_read": ["outlook_write:Planung"], "cal_write": ["kindly"]},
    )
    client.post(
        reverse("assistant:settings"),
        {"action": "key", "provider": "anthropic", "api_key": "sk-synthetic-0000000000000000000000000000"},
    )

    def model(api_key, chosen, system, history, tools, on_text, effort=""):
        tools.run("propose_appointment", {**wanted, "training": True, "alongside": [planned["ref"]]})
        return providers.Answer(text="Soll ich es eintragen?")

    monkeypatch.setitem(providers.PROVIDERS, "anthropic", model)
    monkeypatch.setitem(providers.COMPLETERS, "anthropic", lambda *a, **k: '{"add": []}')
    client.post(reverse("assistant:settings"), {"action": "consent", "agree": "on"})
    client.post(reverse("assistant:settings"), {"action": "areas", "area": ["calendar"]})
    sent = client.post(reverse("assistant:send"), {"text": "Trag das Training aus Planung ein"}).json()
    with db_role("kindly_worker"):
        service.process_pending()
    reply = sent["messages"][-1]["id"]
    assert client.post(reverse("assistant:confirm", args=[reply])).json()["proposal"]["done"]
    with subject_context(ben.subject_id):
        entry = PlanEntry.objects.get()
    assert (str(entry.start), str(entry.end), text(entry)["title"]) == (
        "06:15:00",
        "07:15:00",
        "Ganzkörpertraining (Training)",
    )

    # the training follows its appointment in Planung when the time advisor moves it (ADR-0191)
    from assistant import follow

    outlook.appointments["planung"] = [event("plan", "Ganzkörpertraining", "06:15", "07:15")]  # 07:15 here
    push()
    work()
    with db_role("kindly_worker"):
        assert follow.follow_all() == 1
        assert follow.follow_all() == 0  # in line now
    with subject_context(ben.subject_id):
        entry = PlanEntry.objects.get()
    assert (str(entry.start), str(entry.end)) == ("07:15:00", "08:15:00")
    page = client.get(reverse("assistant:state")).json()["messages"]
    assert any("06:15–07:15" in m["text"] and "07:15–08:15" in m["text"] for m in page)
    push()
    written = [e for e in outlook.events.values() if plain(e.get("subject")) == "Ganzkörpertraining (Training)"]
    assert written and "07:15" in str(written[0]["start"])


def test_an_entry_moves_with_its_ways_when_an_appointment_comes_on_it(client, ben, outlook, totp_for):
    """request, 2026-12-16: kindly's calendar holds the assistant's entries of its field with their details; an
    appointment the time advisor puts on one moves it to the nearest free time of that day, with enough room for
    the way there and back, which stand in the calendar as entries of their own (ADR-0191)."""
    from datetime import time, timedelta

    from assistant import follow
    from assistant.data import Tools
    from planner import entry as E
    from sources import write_settings

    connect(client, "outlook_write")
    push()
    with subject_context(ben.subject_id):
        write_settings.store(connection(ben, "outlook_write"), {"read": True, "read_calendars": ["private"]})
    totp_for(ben)
    client.post(reverse("assistant:settings"), {"action": "areas", "area": ["calendar"]})
    client.post(reverse("assistant:settings"), {"action": "calendars", "cal_write": ["kindly"]})
    day = timezone.localdate() + timedelta(days=2)

    def at(key, title, start, end):  # Berlin is UTC+1 in December
        return {
            "id": key,
            "subject": title,
            "start": {"dateTime": f"{day}T{start}:00.0000000", "timeZone": "UTC"},
            "end": {"dateTime": f"{day}T{end}:00.0000000", "timeZone": "UTC"},
            "isAllDay": False,
            "showAs": "busy",
            "type": "singleInstance",
        }

    outlook.appointments["private"] = [at("dentist", "Zahnarzt", "08:00", "09:00")]  # 09:00 to 10:00 here
    push()
    work()
    with subject_context(ben.subject_id):
        tools = Tools(ben.subject_id, ["calendar"])
        # any entry of the assistant's field, e.g. a doctor's appointment; its way must be free as well
        wanted = {"title": "Physiotherapie", "date": day.isoformat(), "start": "10:15", "end": "11:00"}
        assert "overlaps" in tools.run("propose_appointment", {**wanted, "way_there_minutes": 30})["error"]
        assert "shown" in tools.run("propose_appointment", {**wanted, "way_there_minutes": 15, "way_back_minutes": 20})
        assert tools.proposal["ways"] == [15, 20] and tools.proposal["lines"][-1].endswith("20 min")

        entry = PlanEntry(
            subject_id=ben.subject_id, kind="activity", day=day, start=time(18), end=time(19), origin="assistant"
        )
        E.seal(entry, "Lauftraining locker", "", {"details": "5 km locker\nPace 6:00", "ways": [15, 15]})
        entry.save()
    push()
    written = {plain(e["subject"]): e for e in outlook.events.values()}
    assert written["Lauftraining locker"]["body"]["content"].startswith("5 km locker\nPace 6:00")
    assert "17:45" in written["Hinweg: Lauftraining locker"]["start"]["dateTime"]
    assert "19:15" in written["Rückweg: Lauftraining locker"]["end"]["dateTime"]

    # an appointment comes on the way back: the whole block moves to the nearest free time
    outlook.appointments["private"] = [at("meet", "Kundentermin", "18:05", "19:00")]  # 19:05 to 20:00 here
    push()
    work()
    with db_role("kindly_worker"):
        assert follow.follow_all() == 1
    with subject_context(ben.subject_id):
        moved = PlanEntry.objects.get(subject_id=ben.subject_id, origin="assistant")
    # 07:00 to 19:05 is free: the block 17:35-19:05 ends where the appointment begins
    assert (str(moved.start), str(moved.end)) == ("17:50:00", "18:50:00")
    page = client.get(reverse("assistant:state")).json()["messages"]
    assert any("Lauftraining locker" in m["text"] and "17:50–18:50" in m["text"] for m in page)
    push()
    written = {plain(e["subject"]): e for e in outlook.events.values()}
    assert "17:35" in written["Hinweg: Lauftraining locker"]["start"]["dateTime"]

    # a whole day full: it stays, and the person is told once
    outlook.appointments["private"] = [at("day", "Workshop", "05:00", "20:30")]  # 06:00 to 21:30 here
    push()
    work()
    with db_role("kindly_worker"):
        assert follow.follow_all() == 0
        assert follow.follow_all() == 0
    shown = client.get(reverse("assistant:state")).json()["messages"]
    assert len([m for m in shown if "Lauftraining locker" in m["text"]]) == 2

    # a training in a block set aside for sport stays there, and nothing is told (request, 2026-12-17: the same
    # "moved from 06:15 to 06:15" came again and again)
    with subject_context(ben.subject_id):
        moved.start, moved.end = time(6, 15), time(7, 15)
        E.seal(moved, "Lauftraining locker", "", {"details": "", "ways": [0, 0]})
        moved.save()
    outlook.appointments["private"] = [at("block", "Sport", "04:30", "06:30")]  # 05:30 to 07:30 here
    push()
    work()
    with db_role("kindly_worker"):
        assert follow.follow_all() == 0
        assert follow.follow_all() == 0
    with subject_context(ben.subject_id):
        assert str(PlanEntry.objects.get(subject_id=ben.subject_id, origin="assistant").start) == "06:15:00"
    again = client.get(reverse("assistant:state")).json()["messages"]
    assert len([m for m in again if "Lauftraining locker" in m["text"]]) == 2


def test_kindly_knows_its_own_entries_by_prefix_or_without_one_and_the_assistant_sees_and_removes_them(
    client, ben, outlook, monkeypatch, totp_for
):
    """request, 2026-12-17: "der Assistent scheint Probleme zu haben im Kalender kindly den Termin zu finden" and
    "kindly Termine sollen den prefix 'kindly:' nutzen (soll einstellbar sein). wenn kein prefix gesetzt ist,
    finde eine andere Lösung, damit kindly seine Termine erkennt"."""
    from assistant import providers, service
    from assistant.data import Tools
    from planner import external
    from sources import write_settings

    connect(client, "outlook_write")
    push()  # lists the calendars there
    with subject_context(ben.subject_id):
        assert (
            write_settings.store(connection(ben, "outlook_write"), {"read": True, "read_calendars": ["private"]}) == []
        )
    entry = add(client, ben, title="Spaziergang", start="10:00", end="11:00")
    weekly = add(client, ben, title="Dehnen", start="07:00", end="07:15", weekly="on")
    push()
    written = {plain(e["subject"]): (k, e) for k, e in outlook.events.items()}
    assert written["Spaziergang"][1]["subject"] == "kindly: Spaziergang"  # the prefix, by default
    walk, stretch = written["Spaziergang"][0], written["Dehnen"][0]
    with subject_context(ben.subject_id):
        kept = connection(ben, "outlook_write").options["events"]
    assert kept[str(entry.uid)]["ical"] == f"uid-{walk}"

    day = entry.day

    def event(key, title, **more):
        return {
            "id": key,
            "subject": title,
            "start": {"dateTime": f"{day}T12:00:00.0000000", "timeZone": "UTC"},
            "end": {"dateTime": f"{day}T13:00:00.0000000", "timeZone": "UTC"},
            "isAllDay": False,
            "showAs": "busy",
            "type": "singleInstance",
            **more,
        }

    outlook.appointments["private"] = [
        event("dentist", "Zahnarzt"),
        event("copied", "kindly: Alte Kopie"),  # kindly's by its prefix, whatever its id
        event("occurrence", "Dehnen", type="occurrence", seriesMasterId=stretch),  # one week of the series
        event("linked", "Spaziergang", iCalUId=f"uid-{walk}"),  # as a calendar read as a link shows it
    ]
    push()
    work()
    with subject_context(ben.subject_id):
        assert [a["title"] for a in external.appointments(ben.subject_id, day, day)] == ["Zahnarzt"]

    # no prefix: the titles go without it, and kindly knows its entries by their ids
    with subject_context(ben.subject_id):
        assert write_settings.store(connection(ben, "outlook_write"), {"prefix": ""}) == []
    push()
    assert outlook.events[walk]["subject"] == "Spaziergang"
    work()
    with subject_context(ben.subject_id):
        assert sorted(a["title"] for a in external.appointments(ben.subject_id, day, day)) == [
            "Zahnarzt",
            "kindly: Alte Kopie",  # now an appointment like any other
        ]
        # entries written before kindly kept the iCal UID: asked for once
        conn = connection(ben, "outlook_write")
        conn.options = {
            **conn.options,
            "events": {k: {x: y for x, y in v.items() if x != "ical"} for k, v in conn.options["events"].items()},
            "due": True,
        }
        conn.save(update_fields=["options"])
    push()
    with subject_context(ben.subject_id):
        assert connection(ben, "outlook_write").options["events"][str(entry.uid)]["ical"] == f"uid-{walk}"
    with subject_context(ben.subject_id):
        assert write_settings.store(connection(ben, "outlook_write"), {"prefix": "kindly · plan"}) == []
        assert write_settings.store(connection(ben, "outlook_write"), {"prefix": "<b>"}) != []  # not any text

    # the assistant: it may add entries to kindly's calendar, so it sees them there and may offer to take one out
    totp_for(ben)
    client.post(
        reverse("assistant:settings"),
        {"action": "key", "provider": "anthropic", "api_key": "sk-synthetic-0000000000000000000000000000"},
    )
    client.post(reverse("assistant:settings"), {"action": "consent", "agree": "on"})
    client.post(reverse("assistant:settings"), {"action": "areas", "area": ["calendar"]})
    client.post(reverse("assistant:settings"), {"action": "calendars", "cal_write": ["kindly"]})
    page = client.get(reverse("assistant:settings")).content.decode()
    assert 'name="cal_read" value="kindly" checked' in page
    with subject_context(ben.subject_id):
        seen = Tools(ben.subject_id, ["calendar"]).run("get_calendar", {"start": day.isoformat(), "days": 1})
    entries = seen["days"][0]["entries"]
    assert [(e["title"], e["calendar"], e.get("by_kindly"), e["removable"]) for e in entries] == [
        ("Dehnen", "kindly", True, True),
        ("Spaziergang", "kindly", True, True),
    ]
    assert entries[0]["weekly"] and "by_kindly" in seen

    def model(api_key, chosen, system, history, tools, on_text, effort=""):
        tools.run("propose_removal", {"refs": [entries[1]["ref"]]})
        return providers.Answer(text="Soll ich den Spaziergang herausnehmen?")

    monkeypatch.setitem(providers.PROVIDERS, "anthropic", model)
    monkeypatch.setitem(providers.COMPLETERS, "anthropic", lambda *a, **k: '{"add": []}')
    sent = client.post(reverse("assistant:send"), {"text": "Nimm den Spaziergang raus"}).json()
    with db_role("kindly_worker"):
        service.process_pending()
    reply = sent["messages"][-1]["id"]
    assert client.post(reverse("assistant:confirm", args=[reply])).json()["proposal"]["done"]
    with subject_context(ben.subject_id):
        assert not PlanEntry.objects.filter(pk=entry.pk).exists() and PlanEntry.objects.filter(pk=weekly.pk).exists()
    push()
    assert walk in outlook.deleted and stretch in outlook.events  # gone there too, the weekly one stays


def test_with_full_rights_the_assistant_enters_changes_and_removes_itself_and_plans_the_week(
    client, ben, outlook, monkeypatch, totp_for
):
    """request, 2026-12-17: "dem Assistenten das Recht zu geben, Termine selbständig zu ändern, erstellen oder zu
    löschen ... Weiterhin soll er immer Termine eine Woche im Vorfeld eintragen, bzw. anpassen"."""
    from assistant import advisor, providers, service
    from assistant.data import Tools
    from assistant.models import AssistantSettings, Message
    from assistant.morning import task
    from planner.entry import text

    connect(client, "outlook_write")
    push()
    totp_for(ben)
    client.post(
        reverse("assistant:settings"),
        {"action": "key", "provider": "anthropic", "api_key": "sk-synthetic-0000000000000000000000000000"},
    )
    client.post(reverse("assistant:settings"), {"action": "consent", "agree": "on"})
    client.post(reverse("assistant:settings"), {"action": "areas", "area": ["calendar"]})
    day = (timezone.localdate() + timedelta(days=2)).isoformat()
    walk = {"title": "Spaziergang im Park", "date": day, "start": "10:00", "end": "11:00"}

    # without full rights: a button for each, and a change waits for the person too
    client.post(reverse("assistant:settings"), {"action": "calendars", "cal_write": ["kindly"]})
    with subject_context(ben.subject_id):
        asked = Tools(ben.subject_id, ["calendar"])
        assert "shown" in asked.run("propose_appointment", walk) and not PlanEntry.objects.exists()
        assert "WEEK" not in task(AssistantSettings.for_web().get()) and "plan the coming week" not in task(
            AssistantSettings.for_web().get()
        )
    page = client.get(reverse("assistant:settings")).content.decode()
    assert 'name="cal_auto"' in page and 'name="cal_auto" checked' not in page

    # full rights: the assistant process does it at once, as the person, and says what it did
    client.post(reverse("assistant:settings"), {"action": "calendars", "cal_write": ["kindly"], "cal_auto": "on"})
    assert 'name="cal_auto" checked' in client.get(reverse("assistant:settings")).content.decode()
    with db_role("kindly_worker"), subject_context(ben.subject_id):
        tools = Tools(ben.subject_id, ["calendar"])
        made = tools.run("propose_appointment", {**walk, "training": False})
        assert made["done"].startswith("entered") and tools.proposal is None
        seen = tools.run("get_calendar", {"start": day, "days": 1})
        assert seen["you_act"].startswith("at once")
        changed = tools.run("change_entry", {"ref": made["ref"], "start": "16:00", "end": "17:00"})
        assert changed == {
            "done": "changed: Spaziergang im Park ("
            + f"{timezone.datetime.fromisoformat(day):%d.%m.}"
            + ", 16:00–17:00)"
        }
        second = tools.run("propose_appointment", {**walk, "title": "Dehnen", "start": "08:00", "end": "08:15"})
        assert tools.run("propose_removal", {"refs": [second["ref"]]})["done"] == "removed from the calendar"

        # shown as free (request, 2026-12-18: in the calendar there, and no load in a check; it still holds its time
        routine = tools.run(
            "propose_appointment", {**walk, "title": "Lesen", "start": "21:00", "end": "21:30", "free": True}
        )
        assert routine["done"].startswith("entered")
        evening = str(tools.run("get_calendar", {"start": day, "days": 1}))
    with subject_context(ben.subject_id):
        busy_then = advisor._busy(ben.subject_id, timezone.datetime.fromisoformat(day).date(), [])[0]
    push()
    sent = {plain(v["subject"]): v for v in outlook.events.values()}
    assert sent["Lesen"]["showAs"] == "free" and sent["Spaziergang im Park"]["showAs"] == "busy"
    assert busy_then == 60  # the walk; the routine is no load
    with db_role("kindly_worker"), subject_context(ben.subject_id):
        assert (
            "overlaps"
            in tools.run("propose_appointment", {**walk, "title": "Lesen", "start": "21:00", "end": "21:15"})["error"]
        )
        assert tools.run("change_entry", {"ref": routine["ref"], "free": False})["done"]
        assert tools.run("propose_removal", {"refs": [routine["ref"]]})["done"] == "removed from the calendar"
        entry = PlanEntry.objects.get()
        assert (str(entry.start), text(entry)["title"]) == ("16:00:00", "Spaziergang im Park")
        assert "plan the coming week" in task(AssistantSettings.objects.get())
    assert [a.split(":")[0] for a in tools.actions] == [
        "Eingetragen",
        "Geändert",
        "Eingetragen",
        "Entfernt",
        "Eingetragen",
        "Geändert",
        "Entfernt",
    ]
    assert "Lesen" in str(evening)  # get_calendar named it

    # a turn nobody watches (the morning analysis) tells the person in the chat
    with db_role("kindly_worker"), subject_context(ben.subject_id):
        service.tell_actions(ben.subject_id, tools, "de")
    told = [m for m in client.get(reverse("assistant:state")).json()["messages"] if m["kind"] == "calendar"]
    assert told and told[-1]["text"].startswith("Ich habe deinen Kalender angepasst:")

    # in the chat: the answer shows what it did, and the model knows it in the next turn
    def model(api_key, chosen, system, history, tools, on_text, effort=""):
        if "Danke" in history[-1]["content"]:
            assert "you did in the calendar" in history[-2]["content"]
            return providers.Answer(text="Gern.")
        tools.run("change_entry", {"ref": made["ref"], "title": "Spaziergang am See"})
        return providers.Answer(text="Ich habe den Spaziergang umbenannt.")

    monkeypatch.setitem(providers.PROVIDERS, "anthropic", model)
    monkeypatch.setitem(providers.COMPLETERS, "anthropic", lambda *a, **k: '{"add": []}')
    client.post(reverse("assistant:send"), {"text": "Nenn den Spaziergang um"})
    with db_role("kindly_worker"):
        service.process_pending()
    shown = client.get(reverse("assistant:state")).json()["messages"][-1]
    assert shown["actions"] and shown["actions"][0].startswith("Geändert: Spaziergang im Park")
    client.post(reverse("assistant:send"), {"text": "Danke"})
    with db_role("kindly_worker"):
        service.process_pending()
    assert client.get(reverse("assistant:state")).json()["messages"][-1]["text"] == "Gern."
    with subject_context(ben.subject_id):
        assert Message.objects.filter(status=Message.ERROR).count() == 0


def test_without_full_rights_a_change_waits_for_the_button(client, ben, outlook, monkeypatch, totp_for):
    from assistant import providers, service
    from planner.entry import ref, text

    connect(client, "outlook_write")
    push()
    entry = add(client, ben, title="Laufen", start="18:00", end="19:00")
    totp_for(ben)
    for data in (
        {"action": "key", "provider": "anthropic", "api_key": "sk-synthetic-0000000000000000000000000000"},
        {"action": "consent", "agree": "on"},
        {"action": "areas", "area": ["calendar"]},
        {"action": "calendars", "cal_write": ["kindly"]},
    ):
        client.post(reverse("assistant:settings"), data)

    def model(api_key, chosen, system, history, tools, on_text, effort=""):
        assert "shown" in tools.run("change_entry", {"ref": ref(entry), "start": "17:00", "end": "18:00"})
        return providers.Answer(text="Soll ich es verschieben?")

    monkeypatch.setitem(providers.PROVIDERS, "anthropic", model)
    monkeypatch.setitem(providers.COMPLETERS, "anthropic", lambda *a, **k: '{"add": []}')
    sent = client.post(reverse("assistant:send"), {"text": "Schieb das Laufen eine Stunde vor"}).json()
    with db_role("kindly_worker"):
        service.process_pending()
    with subject_context(ben.subject_id):
        assert str(PlanEntry.objects.get().start) == "18:00:00"  # nothing yet
    reply = sent["messages"][-1]["id"]
    assert client.post(reverse("assistant:confirm", args=[reply])).json()["proposal"]["done"]
    with subject_context(ben.subject_id):
        moved = PlanEntry.objects.get()
    assert (str(moved.start), str(moved.end), text(moved)["title"]) == ("17:00:00", "18:00:00", "Laufen")


def test_a_calendar_only_for_orientation_never_counts_as_busy_time(client, ben, outlook):
    """ADR-0191: a personal assistant got kindly's veto for a five-minute trial appointment, "the day is
    overloaded": nearly all of it a template calendar. "Ich möchte, dass Termine im Kalender
    Planung nicht als belegte Zeit zählt." Ticked for orientation only, a calendar is shown but never busy time;
    its sport times still say where a training fits."""
    from datetime import time, timedelta

    from assistant import advisor
    from planner import external, slots
    from sources import write_settings

    outlook.more_calendars = [{"id": "planung", "name": "Planung", "canEdit": False}]
    connect(client, "outlook_write")
    push()
    day = timezone.localdate() + timedelta(days=2)

    def event(key, title, start, end):  # Berlin is UTC+1 in December
        return {
            "id": key,
            "subject": title,
            "start": {"dateTime": f"{day}T{start}:00.0000000", "timeZone": "UTC"},
            "end": {"dateTime": f"{day}T{end}:00.0000000", "timeZone": "UTC"},
            "isAllDay": False,
            "showAs": "busy",
            "type": "singleInstance",
        }

    outlook.appointments["planung"] = [
        event("sleep", "Garten", "00:00", "05:00"),  # 01:00 to 06:00 here
        event("learn", "Werkstatt", "05:00", "16:00"),  # 06:00 to 17:00 here
        event("yoga", "Yoga", "16:00", "17:00"),  # 17:00 to 18:00 here
        event("evening", "Lesen", "17:00", "22:00"),  # 18:00 to 23:00 here
    ]
    outlook.appointments["private"] = [event("dentist", "Zahnarzt", "09:00", "10:00")]  # 10:00 to 11:00 here
    trial = [(slots._local(day, time(14, 30)), slots._local(day, time(14, 35)))]

    def counted(chosen):
        with subject_context(ben.subject_id):
            write_settings.store(
                connection(ben, "outlook_write"),
                {"read": True, "read_calendars": ["private", "planung"], "plan_calendars": chosen},
            )
        push()
        work()
        with subject_context(ben.subject_id):
            free = slots.free(ben.subject_id, day, 1, 30, training=True)[0]
            shown = {a["title"]: a for a in external.appointments(ben.subject_id, day, day)}
            return advisor._busy_minutes(ben.subject_id, day, trial), free, shown

    busy, free, shown = counted([])
    assert busy >= advisor.BUSY_VETO and free["free"] == [["17:00", "18:00"]]  # as it was: only the yoga is free

    busy, free, shown = counted(["planung"])
    assert busy == 65  # the dentist and the five minutes of the trial: no veto any more
    assert shown["Werkstatt"]["plan"] and not shown["Werkstatt"]["busy"] and shown["Zahnarzt"]["busy"]
    assert ["07:00", "10:00"] in free["free"] and ["11:00", "21:00"] in free["free"]
    assert free["sport_blocks"] == [["17:00", "18:00"]]  # Yoga still says where a training fits

    # the assistant sees the template apart from the day (ADR-0191: the morning analysis advised something
    # for an appointment that stood only in "Planung")
    from assistant.calendars import Rights
    from assistant.data import Tools

    with subject_context(ben.subject_id):
        tools = Tools(ben.subject_id, ["calendar"])
        keys = {a["calendar_key"] for a in shown.values()}
        tools._calendars = Rights(read=keys, names={k: k for k in keys})
        seen = tools.run("get_calendar", {"start": day.isoformat(), "days": 1})
    (today,) = seen["days"]
    assert [e["title"] for e in today["entries"]] == ["Zahnarzt"]
    assert [e["title"] for e in today["template_only"]] == ["Garten", "Werkstatt", "Yoga", "Lesen"]
    assert "not happening" in seen["template_only"]


def test_ticked_calendars_stay_ticked_after_saving_and_a_compare(client, ben, outlook):
    """request, 2026-12-17: "wenn ich das einstelle und speichere steht da zwar, dass das gespeichert wurde, allerdings
    wenn ich das Menü erneut aufrufe sind die Haken in den Boxen nicht mehr da"."""
    import json

    outlook.more_calendars = [{"id": "planung", "name": "Planung", "canEdit": False}]
    connect(client, "outlook_write")
    push()

    def shown():
        page = client.get("/api/v1/sources/outlook_write").json()
        return {s["key"]: s["value"] for s in page["write_settings"]}

    before = shown()
    answer = client.put(
        "/api/v1/sources/outlook_write/write-settings",
        data=json.dumps(
            {
                "values": {
                    **before,
                    "read": True,
                    "read_calendars": ["private", "planung"],
                    "plan_calendars": ["planung"],
                }
            }
        ),
        content_type="application/json",
    )
    assert answer.json()["said"][0]["level"] == "success", answer.json()
    assert shown()["plan_calendars"] == ["planung"] and shown()["read_calendars"] == ["private", "planung"]
    push()
    work()
    push()
    assert shown()["plan_calendars"] == ["planung"] and shown()["read_calendars"] == ["private", "planung"]


def test_shared_calendars_count_only_what_concerns_the_person(client, ben, outlook, monkeypatch):
    """ADR-0191: in a calendar shared with another person some appointments are only the other's, some are
    notes for the other; they are no busy time. A beginning of a title counts only in the shared
    calendars, the assistant assesses the rest by the person's description, the person's word comes first; free
    ones, reminders without length and the same appointment in two calendars count no more than they are."""
    from datetime import time

    from assistant import advisor, involve, providers, service
    from planner import external, slots
    from planner.models import Involvement
    from sources import write_settings

    outlook.more_calendars = [{"id": "family", "name": "Familie", "canEdit": True}]
    connect(client, "outlook_write")
    push()
    day = timezone.localdate() + timedelta(days=2)

    def event(key, title, start, end, show="busy"):  # Berlin is UTC+1 in December
        return {
            "id": key,
            "subject": title,
            "start": {"dateTime": f"{day}T{start}:00.0000000", "timeZone": "UTC"},
            "end": {"dateTime": f"{day}T{end}:00.0000000", "timeZone": "UTC"},
            "isAllDay": False,
            "showAs": show,
            "type": "singleInstance",
        }

    outlook.appointments["family"] = [
        event("halle", "Alex Termin", "07:00", "15:00"),  # only the other's, by the beginning of the title
        event("rehab", "INFO - Kurs", "07:00", "16:00"),  # a note for the other: the real time is elsewhere
        event("box", "Pflanzen gießen", "05:00", "05:00"),  # a reminder without length
        event("free", "Info Ferien", "07:00", "16:00", show="free"),
        event("farewell2", "Feier", "16:00", "19:00"),  # the same as in the own calendar
        event("dance", "Kino", "19:30", "21:00"),  # together
    ]
    outlook.appointments["private"] = [
        event("doc", "Arzt", "08:00", "09:00"),
        event("lunch", "Mittagspause", "12:00", "12:45"),  # held time, but no load
        event("pick", "Alex abholen", "09:30", "10:00"),  # the own calendar: the rule does not apply
        event("farewell", "Feier", "16:00", "19:00"),
    ]
    note = "Geteilt mit meinem Partner Alex. 'INFO -' sind Hinweise für Alex, die echte Zeit steht woanders."
    with subject_context(ben.subject_id):
        assert not write_settings.store(
            connection(ben, "outlook_write"),
            {
                "read": True,
                "read_calendars": ["private", "family"],
                "shared_calendars": ["family"],
                "not_busy_titles": "Alex, Oma",
                "shared_note": note,
            },
        )
    push()
    work()
    trial = [(slots._local(day, time(12)), slots._local(day, time(12, 30)))]

    def busy():
        with subject_context(ben.subject_id):
            return advisor._busy(ben.subject_id, day, trial)

    with subject_context(ben.subject_id):
        shown = {a["title"]: a for a in external.appointments(ben.subject_id, day, day)}
        # the calendar widget offers each calendar by itself (request, 2026-12-18
        offered = external.calendar_choices(ben.subject_id)
        assert offered["outlook_write:Familie"] == "Familie" and offered["outlook_write:Privat"] == "Privat"
    assert shown["Alex Termin"]["others"] and shown["Alex Termin"]["others_why"] == "rule"
    assert not shown["Alex Termin"]["busy"] and not shown["Alex abholen"]["others"]
    assert shown["INFO - Kurs"]["to_assess"] and shown["Kino"]["to_assess"] and not shown["Arzt"]["to_assess"]
    before, counted = busy()
    assert before == 810  # 08:00 to 20:00 with the note not yet assessed, and dancing
    assert any("INFO - Kurs" in c and "not yet assessed; the assessment has not run yet" in c for c in counted)

    def refused(system, text):
        raise providers.ProviderError("rate_limit")

    monkeypatch.setattr(service, "completion_for", lambda subject_id, max_tokens=200: refused)
    with db_role("kindly_worker"):  # trouble with the model: the check names it (2026-12-18)
        assert involve.assess_all() == 0
    assert any("INFO - Kurs" in c and "failed: rate_limit" in c for c in busy()[1])

    calls = []

    def model(system, text):  # the description says: notes beginning with "INFO -" are not the person's time
        calls.append(text)
        assert note in text and "Alex Termin" not in text and "Arzt" not in text and "Pflanzen" not in text
        lines = [line for line in text.splitlines() if line[:1].isdigit()]
        return json.dumps({line.split(".")[0]: "| INFO -" not in line for line in lines})

    monkeypatch.setattr(service, "completion_for", lambda subject_id, max_tokens=200: model)
    with db_role("kindly_worker"):  # finds him across people (sources 0026), assesses as him
        assert involve.assess_all() == 3  # the note, the farewell there, dancing
        assert involve.assess_all() == 0  # nothing new: no second call
    assert len(calls) == 1
    after, counted = busy()
    assert after == 390  # doctor 1 h, pick-up 0.5 h, farewell 3 h once, dancing 1.5 h, the trial 0.5 h
    assert [c.split(" ")[0] for c in counted] == ["Feier", "Kino", "Arzt", "Alex"]
    assert "Privat]" in counted[2] and "Familie]" in counted[1]  # where each one came from

    with subject_context(ben.subject_id), db_role("kindly_worker"):  # the person's word in the chat
        assert involve.mark(ben.subject_id, shown["Kino"]["ref"], False)["title"] == "Kino"
        assert involve.mark(ben.subject_id, shown["Alex Termin"]["ref"], True) is not None
        assert involve.mark(ben.subject_id, shown["Arzt"]["ref"], False) is None  # not a shared calendar
    assert (
        busy()[0] == 660
    )  # dancing out, the other's appointment in by the person's word: 08:00 to 16:00, 17:00 to 20:00

    with subject_context(ben.subject_id):  # another description: assessed again, his word stays
        write_settings.store(connection(ben, "outlook_write"), {"shared_note": note + " Kino machen wir zusammen."})
        again = {a["title"]: a for a in external.appointments(ben.subject_id, day, day)}
        assert again["INFO - Kurs"]["to_assess"] and not again["Kino"]["to_assess"] and not again["Kino"]["busy"]
        assert Involvement.objects.filter(subject_id=ben.subject_id, by="person").count() == 2


def test_a_shared_calendar_without_a_description_counts_all_but_the_titles(client, ben, outlook):
    """Without a description nothing waits for an assessment, and no calendar ticked: the beginning of a title
    applies nowhere."""
    from planner import external
    from sources import write_settings

    outlook.more_calendars = [{"id": "family", "name": "Familie", "canEdit": True}]
    connect(client, "outlook_write")
    push()
    day = timezone.localdate() + timedelta(days=1)
    outlook.appointments["family"] = [
        {
            "id": "halle",
            "subject": "Alex Termin",
            "start": {"dateTime": f"{day}T07:00:00.0000000", "timeZone": "UTC"},
            "end": {"dateTime": f"{day}T15:00:00.0000000", "timeZone": "UTC"},
            "isAllDay": False,
            "showAs": "busy",
            "type": "singleInstance",
        }
    ]
    with subject_context(ben.subject_id):
        write_settings.store(
            connection(ben, "outlook_write"),
            {"read": True, "read_calendars": ["private", "family"], "not_busy_titles": "Alex"},
        )
    push()
    work()
    with subject_context(ben.subject_id):
        (found,) = external.appointments(ben.subject_id, day, day)
        assert found["busy"] and not found["others"] and not found["to_assess"]
        write_settings.store(connection(ben, "outlook_write"), {"shared_calendars": ["family"]})
        (found,) = external.appointments(ben.subject_id, day, day)
        assert not found["busy"] and found["others"] and not found["to_assess"]


def test_daily_routines_on_the_persons_list_never_count_as_load(client, ben, outlook, monkeypatch, totp_for):
    """request, 2026-12-20: "Zähle Termine, deren Titel mit diesen Wörtern beginnt, nicht als Belastung … tägliche
    Routinen … Das ist jetzt spezifisch, aber ich will das im allgemeinen Regeln können." The person, kindly's
    assistant and the personal assistant keep beginnings of titles; such appointments hold their time but are not
    counted in how full a day is."""
    from datetime import time, timedelta

    from assistant import advisor, mcp
    from assistant.calendars import Rights
    from assistant.data import Tools
    from planner import external, routines, slots

    connect(client, "outlook_write")
    push()
    day = timezone.localdate() + timedelta(days=2)

    def event(key, title, start, end):  # Berlin is UTC+1 in December
        return {
            "id": key,
            "subject": title,
            "start": {"dateTime": f"{day}T{start}:00.0000000", "timeZone": "UTC"},
            "end": {"dateTime": f"{day}T{end}:00.0000000", "timeZone": "UTC"},
            "isAllDay": False,
            "showAs": "busy",
            "type": "singleInstance",
        }

    outlook.appointments["private"] = [
        event("work", "Arbeit", "06:00", "15:00"),  # 07:00 to 16:00 here
        event("shower", "Duschen und Anziehen", "05:00", "05:30"),  # 06:00 to 06:30 here
        event("evening", "lesen", "19:00", "21:00"),  # 20:00 to 22:00 here, written small
    ]
    from sources import write_settings

    with subject_context(ben.subject_id):
        write_settings.store(connection(ben, "outlook_write"), {"read": True, "read_calendars": ["private"]})
    push()
    work()
    trial = [(slots._local(day, time(17)), slots._local(day, time(17, 30)))]

    def busy():
        with subject_context(ben.subject_id):
            return advisor._busy_minutes(ben.subject_id, day, trial)

    assert busy() == 9 * 60 + 30 + 120 + 30  # all of it, as before

    # the personal assistant adds two beginnings on the person's word
    from assistant import views as assistant_views

    monkeypatch.setattr(assistant_views, "allowed", lambda user: True)
    totp_for(ben)  # an advisor only with the second factor, on every call
    said = mcp._call(ben, "set_load_rules", {"add": ["Duschen", "Lesen"], "why": "Routinen"})
    assert not said["isError"] and "Duschen" in said["content"][0]["text"]
    assert busy() == 9 * 60 + 30  # work and the trial; the routines still hold their time
    with subject_context(ben.subject_id):
        shown = {a["title"]: a for a in external.appointments(ben.subject_id, day, day)}
        assert shown["lesen"]["routine"] and shown["lesen"]["busy"] and not shown["Arbeit"]["routine"]
        assert external.load(list(shown.values()), day)["busy_minutes"] == 9 * 60
        assert ["06:00", "06:30"] not in slots.free(ben.subject_id, day, 1, 30)[0]["free"]  # still held
        kept = routines.rules(ben.subject_id)
    assert [(r["start"], r["by"], r["why"]) for r in kept] == [
        ("Duschen", "planner", "Routinen"),
        ("Lesen", "planner", "Routinen"),
    ]

    # kindly's assistant lists and takes one out; get_calendar says why it is not counted
    with subject_context(ben.subject_id):
        tools = Tools(ben.subject_id, ["calendar"])
        keys = {a["calendar_key"] for a in shown.values()}
        tools._calendars = Rights(read=keys, names={k: k for k in keys})
        seen = tools.run("get_calendar", {"start": day.isoformat(), "days": 1})
        marked = {e["title"]: e for e in seen["days"][0]["entries"]}
        assert "no_load" in marked["Duschen und Anziehen"] and "no_load" not in marked["Arbeit"]
        assert tools.run("set_load_rules", {})["rules"] == ["Duschen", "Lesen"]
        assert tools.run("set_load_rules", {"remove": ["duschen"]})["removed"] == ["Duschen"]
    assert busy() == 9 * 60 + 30 + 30

    # the person sees and changes the list on the calendar page
    listed = client.get("/api/v1/calendar/load-rules").json()
    assert [r["start"] for r in listed["rules"]] == ["Lesen"] and listed["most"] == routines.MOST
    changed = client.post(
        "/api/v1/calendar/load-rules", {"add": ["  Rasieren ", "Lesen"], "remove": []}, "application/json"
    ).json()
    assert [(r["start"], r["by"]) for r in changed["rules"]] == [("Lesen", "planner"), ("Rasieren", "person")]
    with subject_context(ben.subject_id):
        assert routines.change(ben.subject_id, [f"r{n}" for n in range(60)])["refused_too_many"]
        assert len(routines.rules(ben.subject_id)) == routines.MOST
