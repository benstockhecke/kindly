"""The start page's API (ADR-0162; home/api.py): the same collection step as the page of home/views.py, so both
show the same while the widgets move to the app one kind after the other."""

import json
from datetime import timedelta

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import start_page
from core.rls import ensure_subject
from test_analysis import client_for, synthetic_days, work

pytestmark = pytest.mark.django_db
PULSE = "loinc:40443-4"


@pytest.fixture
def alice(make_user):
    user = make_user("alice@example.com")
    ensure_subject(user.subject_id)
    return user


def test_the_start_gives_the_value_widgets_with_the_words_of_the_assessment(alice):
    synthetic_days(alice)
    client = client_for("alice@example.com")
    client.get("/api/v1/analysis")
    work()
    client.get("/api/v1/analysis")
    found = client.get("/api/v1/home/start").json()
    assert found["professional"] is False and found["columns"] == 12 and found["greeting"] and not found["fixed"]
    assert found["statement"] and "üblichen Bereich" in found["statement"]["overall"]  # the statement of the day
    values = [w for w in found["widgets"] if w["body"]["kind"] == "value"]
    pulse = next(w for w in values if w["body"]["href"] == reverse("health:concept", args=[PULSE]))
    body = pulse["body"]
    assert pulse["title"] == body["name"] == "Ruhepuls" and pulse["w"] >= 1 and pulse["h"] >= 1
    # the product's statements come finished from the server (health.assess): number, label and rating as text
    assert body["value"].endswith("/min") and body["label"] and "üblichen Bereich" in body["words"]
    assert (
        body["sentence"].startswith("Ruhepuls: ") and body["meta"] and body["tone"] in ("neutral", "good", "attention")
    )
    assert body["usual"].endswith("/min") and body["band"][0] < body["band"][1]
    # what the app draws comes raw: a value per day of the widget's period, the newest last
    assert 20 < len(body["series"]) <= body["days"] + 1
    last_day, last_value = body["series"][-1]
    assert last_day >= (timezone.localdate() - timedelta(days=2)).isoformat() and isinstance(last_value, float)
    assert body["duration"] is None and body["clock"] is None and body["decimals"] == 0
    # every widget says its kind; a kind that has not moved says "pending" and keeps its place
    from home.api import MOVED

    for w in found["widgets"]:
        assert w["title"]
        assert (w["body"]["kind"] == "pending") == (w["type"] not in MOVED), w["type"]


def test_the_start_says_what_waits(alice):
    client = client_for("alice@example.com")
    found = client.get("/api/v1/home/start").json()
    kinds = {n["kind"] for n in found["notices"]}
    assert ("modules" in kinds) == (not alice.modules_chosen)
    for notice in found["notices"]:
        assert notice["count"] >= 1 and notice["href"].startswith("/")
    assert found["widgets"], "a new account gets the default page"


def test_the_start_is_only_for_the_signed_in_person_and_only_their_own(client, alice, make_user):
    assert client.get("/api/v1/home/start").status_code == 401
    synthetic_days(alice)
    bob = make_user("bob@example.com")
    ensure_subject(bob.subject_id)
    found = client_for("bob@example.com").get("/api/v1/home/start").json()
    assert all(w["body"]["kind"] != "value" for w in found["widgets"])  # nothing of alice's values


def test_the_start_page_is_a_page_of_the_app_in_its_own_frame(alice):
    client = client_for("alice@example.com")
    page = start_page(client)
    assert 'id="app"' in page and '"frame": "home"' in page and "content--full" in page
    assert "content--wide" in client.get(reverse("health:nights")).content.decode()


def _body(found, kind):
    return next(w["body"] for w in found["widgets"] if w["type"] == kind)


def test_the_widgets_of_sentences(alice):
    from core.rls import subject_context
    from home import widgets as W
    from sources.models import SourceConnection

    synthetic_days(alice)
    with subject_context(alice.subject_id):
        SourceConnection.objects.create(subject_id=alice.subject_id, source="garmin", initial_depth_days=30)
    client = client_for("alice@example.com")
    client.get("/api/v1/analysis")
    work()
    client.get("/api/v1/analysis")
    for kind in W.KINDS:
        client.post(reverse("home:add"), {"type": kind})
    found = client.get("/api/v1/home/start").json()
    page = json.dumps(found, ensure_ascii=False)
    assert {w["type"] for w in found["widgets"]} == set(W.KINDS)

    today = _body(found, "today")
    assert today["calendar"].endswith("?view=day") and today["diary"] and today["plan"]
    assert all(link["label"] in page and link["href"].startswith("/") for link in today["daily"])

    sources = _body(found, "sources")
    labels = {row["label"] for row in sources["rows"]}
    assert labels and all(label in page for label in labels)
    garmin = next(row for row in sources["rows"] if row["label"].startswith("Garmin"))
    assert garmin["has_data"] and garmin["measured"] and garmin["status"] in page

    shares = _body(found, "shares")
    assert shares["mine"] == [] and shares["to_me"] == [] and shares["href"] == reverse("sharing:index")

    review = _body(found, "week_review")
    assert review["first"] < review["last"] and all(text in page for text in review["watch"] + review["good"])

    patterns, trends = _body(found, "patterns"), _body(found, "trends")
    for card in patterns["cards"] + trends["cards"]:
        assert card["name"] in page and card["href"].startswith("/")
    for card in trends["cards"]:
        assert card["path"].startswith("M") and card["path"] in page

    sleep = _body(found, "sleep_regularity")
    assert sleep["text"] is None or sleep["text"] in page


def test_an_open_reminder_of_today_is_ticked_over_the_api(make_user):
    from core.rls import subject_context
    from reminders.models import Reminder, ReminderMark

    now = timezone.localtime()
    if now.hour == 0 and now.minute < 15:
        pytest.skip("too close to midnight")
    alice = make_user("alice@example.com", view_mode="simple")  # the start page with "Today"
    client = client_for("alice@example.com")
    earlier = (now - timedelta(minutes=10)).strftime("%H:%M")
    client.post(
        reverse("reminders:index"), {"action": "add", "kind": "own", "title": "Synthetic plants", "time": [earlier]}
    )
    with subject_context(alice.subject_id):
        reminder = Reminder.objects.get()

    def today():
        return _body(client.get("/api/v1/home/start").json(), "today")["lines"]

    line = next(line for line in today() if line["title"] == "Synthetic plants")
    assert line["done"] == {"uid": str(reminder.uid), "day": timezone.localdate().isoformat(), "time": earlier}
    assert line["later"] is False and line["href"] and line["status"] is None

    def send(who, body):
        return who.post("/api/v1/reminders/done", body, content_type="application/json")

    make_user("bob@example.com")
    assert send(client_for("bob@example.com"), line["done"]).status_code == 404  # not bob's reminder
    assert send(client, {**line["done"], "time": "13:37"}).status_code == 404  # not one of its times
    assert send(client, {**line["done"], "day": "soon"}).status_code == 422
    assert send(client, line["done"]).json() == {"done": True}
    with subject_context(alice.subject_id):
        assert ReminderMark.objects.filter(reminder=reminder, state="done").count() == 1
    assert "Synthetic plants" not in [line["title"] for line in today()]


def _send(client, path, body):
    return client.post(path, body, content_type="application/json")


def _with_every_widget(client):
    from home import widgets as W

    for kind in W.KINDS:
        client.post(reverse("home:add"), {"type": kind})
    return client.get("/api/v1/home/start").json()


def test_a_check_in_over_the_api_counts_only_moved_sliders(alice):
    from core.rls import subject_context
    from sources.models import RawRecord

    client = client_for("alice@example.com")
    found = _with_every_widget(client)
    widget = next(w for w in found["widgets"] if w["type"] == "checkin")
    scale = widget["body"]["scales"][0]
    assert widget["title"] and scale["text"] and scale["low"] and scale["high"] and widget["body"]["diary"]
    assert all(step.isdigit() for step in scale["examples"])
    nothing = _send(client, "/api/v1/mind/moment", {"ratings": {}}).json()
    assert nothing["saved"] is False and nothing["said"][0]["level"] == "error"
    saved = _send(client, "/api/v1/mind/moment", {"ratings": {scale["key"]: 70, "no.such": 10}}).json()
    assert saved["saved"] is True and saved["said"][0] == {
        "level": "success",
        "text": "Gespeichert.",
        "html": False,
        "field": None,
    }
    with subject_context(alice.subject_id):
        entries = RawRecord.objects.filter(data_type__startswith="mind_")
        assert entries.count() == 1 and '"value": 70' in json.dumps(entries.get().payload)
    # what was said went with the answer: no page shows it again
    assert "Gespeichert." not in start_page(client)
    assert _send(client, "/api/v1/mind/moment", {"ratings": {scale["key"]: "much"}}).status_code == 422


def test_a_slider_shows_todays_course_below_it_when_chosen(alice):
    """request, 2026-12-21: "in dem Stimmungs/Anspannungs … Widget will ich einstellen können, dass unten tabellarisch
    oder auch als kleines Diagramm der Tagesverlauf angezeigt wird"."""
    client = client_for("alice@example.com")
    found = _with_every_widget(client)
    widget = next(w for w in found["widgets"] if w["type"] == "checkin")
    assert widget["settings"]["course"] == "none" and widget["body"]["today"] == []
    key = widget["body"]["scales"][0]["key"]
    assert _send(client, "/api/v1/mind/moment", {"ratings": {key: 40}}).json()["saved"]
    assert _send(client, "/api/v1/mind/moment", {"ratings": {"no.such": 10}}).status_code in (200, 422)
    wid = widget["id"]
    stored = client.put(
        f"/api/v1/home/widgets/{wid}/settings",
        {"settings": {"scale": key, "course": "table"}},
        content_type="application/json",
    )
    assert stored.status_code == 200
    again = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["id"] == wid)
    assert again["body"]["course"] == "table" and [r["value"] for r in again["body"]["today"]] == [40]
    wrong = client.put(
        f"/api/v1/home/widgets/{wid}/settings",
        {"settings": {"scale": key, "course": "pie"}},
        content_type="application/json",
    )
    assert wrong.status_code == 200
    shown = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["id"] == wid)
    assert shown["settings"]["course"] == "none"  # only the known ways


def test_a_slider_may_carry_a_free_text_field_kept_in_the_diary(alice):
    """request, 2026-12-21: "außerdem möchte ich dort noch die zusätzliche Option eines Freitextfeldes haben"."""
    from core.rls import subject_context
    from mind import diary

    client = client_for("alice@example.com")
    widget = next(w for w in _with_every_widget(client)["widgets"] if w["type"] == "checkin")
    assert widget["settings"]["note"] is False and widget["body"]["note"] is False
    key, wid = widget["body"]["scales"][0]["key"], widget["id"]
    client.put(
        f"/api/v1/home/widgets/{wid}/settings",
        {"settings": {"scale": key, "note": True}},
        content_type="application/json",
    )
    shown = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["id"] == wid)
    assert shown["body"]["note"] is True
    saved = _send(client, "/api/v1/mind/moment", {"ratings": {}, "note": "Synthetischer Satz zum Test"}).json()
    assert saved["saved"] is True  # a note alone is an entry
    with subject_context(alice.subject_id):
        notes = diary.notes_for_export(alice.subject_id)
    assert [n.get("text") or n.get("note") for n in notes] == ["Synthetischer Satz zum Test"]


def test_a_quick_entry_over_the_api_is_read_and_checked_like_the_form(alice):
    from core.rls import subject_context
    from health.models import Observation

    weight = "loinc:29463-7"
    client = client_for("alice@example.com")
    found = _with_every_widget(client)
    body = _body(found, "quick_entry")
    assert body["today"] == timezone.localdate().isoformat() and body["profile"].startswith("/")
    assert body["fields"] or body["labs"]

    def enter(values, **more):
        return _send(client, "/api/v1/home/entry", {"entry": "body", "values": values, **more}).json()

    refused = enter({weight: "8140"})
    assert refused["saved"] is False and "plausibel" in refused["said"][0]["text"]
    assert enter({})["saved"] is False
    tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
    assert enter({weight: "81,4"}, day=tomorrow)["saved"] is False
    stored = enter({weight: "81,4"})
    assert stored["saved"] is True and stored["said"][0]["text"].startswith("Gespeichert")
    with subject_context(alice.subject_id):
        assert Observation.objects.get(concept_id=weight).value == pytest.approx(81.4)
    # the old form still stores the same way
    client.post(reverse("home:entry"), {"entry": "body", weight: "82"})
    with subject_context(alice.subject_id):
        assert Observation.objects.filter(concept_id=weight).count() >= 1


def test_muscle_soreness_over_the_api(alice, make_user):
    client = client_for("alice@example.com")
    found = _with_every_widget(client)
    today = timezone.localdate()
    first = _body(found, "soreness")["map"]
    assert (
        first["day"] == today.isoformat() and first["is_today"] and first["next"] is None and first["entered"] is None
    )
    assert {m["key"] for m in first["muscles"]} >= {"chest", "quads"} and [lv["level"] for lv in first["levels"]] == [
        0,
        1,
        2,
        3,
    ]
    assert [f["side"] for f in first["figures"]] == ["front", "back"]
    shapes = [s for f in first["figures"] for s in f["shapes"]]
    assert shapes and all(s["svg"].startswith("<") and "<script" not in s["svg"] for s in shapes)
    saved = _send(
        client, "/api/v1/health/soreness", {"day": today.isoformat(), "levels": {"chest": 2, "nose": 3}}
    ).json()
    assert saved == {
        "saved": True,
        "said": [{"level": "success", "text": "Muskelkater gespeichert.", "html": False, "field": None}],
    }
    now = client.get(f"/api/v1/health/soreness/{today.isoformat()}").json()
    levels = {m["key"]: m["level"] for m in now["muscles"]}
    assert levels["chest"] == 2 and levels["quads"] == 0 and now["entered"]
    before = client.get(f"/api/v1/health/soreness/{(today - timedelta(days=1)).isoformat()}").json()
    assert before["is_today"] is False and before["next"] == today.isoformat()
    assert all(m["level"] == 0 for m in before["muscles"])  # every day starts empty
    make_user("bob@example.com")
    other = client_for("bob@example.com").get(f"/api/v1/health/soreness/{today.isoformat()}").json()
    assert all(m["level"] == 0 for m in other["muscles"]) and other["entered"] is None
    assert client.get("/api/v1/health/soreness/someday").status_code == 422


def test_the_page_is_arranged_over_the_api_checked_as_before(alice, make_user):
    from core.rls import subject_context
    from home import widgets as W
    from home.models import HomeLayout

    client = client_for("alice@example.com")
    found = client.get("/api/v1/home/start").json()
    assert found["view_mode"] == reverse("view_mode")
    kinds = {k["key"]: k for k in found["kinds"]}
    assert set(kinds) == set(W.KINDS) and kinds["value"]["min"] == list(W.KINDS["value"].min_size)
    places = [{k: w[k] for k in ("id", "x", "y", "w", "h")} for w in found["widgets"]]
    first, rest = places[0], places[1:]

    def put(widgets, who=client):
        return who.put("/api/v1/home/layout", {"widgets": widgets}, content_type="application/json")

    # a size no kind allows and a place outside the grid: the server answers with what it stored
    stored = put([{**first, "x": 40, "w": 99, "h": 99}, *rest]).json()["widgets"]
    kind = W.KINDS[found["widgets"][0]["type"]]
    mine = next(w for w in stored if w["id"] == first["id"])
    assert mine["w"] <= kind.max_size[0] and mine["h"] <= kind.max_size[1] and mine["x"] + mine["w"] <= W.COLUMNS
    assert len(stored) == len(places)
    for a in stored:  # never an overlap
        for b in stored:
            assert a is b or not (
                a["x"] < b["x"] + b["w"]
                and b["x"] < a["x"] + a["w"]
                and a["y"] < b["y"] + b["h"]
                and b["y"] < a["y"] + a["h"]
            )
    # one left out is removed; settings stay as they were
    with subject_context(alice.subject_id):
        settings_before = {w["id"]: w["s"] for w in HomeLayout.objects.get().widgets}
    after = put(rest).json()["widgets"]
    assert {w["id"] for w in after} == {w["id"] for w in rest}
    with subject_context(alice.subject_id):
        kept = HomeLayout.objects.get().widgets
    assert all(w["s"] == settings_before[w["id"]] for w in kept)
    # a new widget comes on top; an unknown kind and a foreign id change nothing
    added = client.post("/api/v1/home/widgets", {"type": "week_review"}, content_type="application/json").json()
    now = client.get("/api/v1/home/start").json()["widgets"]
    new = next(w for w in now if w["id"] == added["id"])
    assert new["type"] == "week_review" and new["y"] == 0
    assert client.post("/api/v1/home/widgets", {"type": "no_such"}, content_type="application/json").status_code == 404
    make_user("bob@example.com")
    bob = client_for("bob@example.com")
    bob.get("/api/v1/home/start")
    assert (
        put([{**new, "x": 3}], who=bob).json()["widgets"] == []
    )  # none of these ids is bob's: his page loses nothing else
    assert put("x").status_code == 422


def test_the_order_on_a_phone_is_set_apart_from_the_big_screen(alice):
    """request, 2026-12-18: "eine Möglichkeit die Reihenfolge der Widgets festzulegen, getrennt von der Aufteilung in der
    Desktopversion"."""
    client = client_for("alice@example.com")
    found = client.get("/api/v1/home/start").json()["widgets"]
    by_screen = sorted(found, key=lambda w: (w["y"], w["x"]))
    assert [w["phone"] for w in by_screen] == list(range(len(found)))  # until set: as on the big screen
    wanted = [w["id"] for w in reversed(by_screen)]
    stored = client.put("/api/v1/home/phone-order", {"ids": [*wanted[:2], "nope"]}, content_type="application/json")
    assert stored.json()["ids"][:2] == wanted[:2] and "nope" not in stored.json()["ids"]
    now = {w["id"]: w for w in client.get("/api/v1/home/start").json()["widgets"]}
    assert now[wanted[0]]["phone"] == 0 and now[wanted[1]]["phone"] == 1
    assert {i: (w["x"], w["y"]) for i, w in now.items()} == {w["id"]: (w["x"], w["y"]) for w in found}  # unchanged
    # moved on the big screen: the phone keeps its order
    places = [{k: w[k] for k in ("id", "x", "y", "w", "h")} for w in now.values()]
    client.put("/api/v1/home/layout", {"widgets": places}, content_type="application/json")
    again = {w["id"]: w["phone"] for w in client.get("/api/v1/home/start").json()["widgets"]}
    assert again[wanted[0]] == 0 and again[wanted[1]] == 1


def test_the_simple_view_and_accompanying_accounts_are_not_arranged_here(make_user):
    make_user("simple@example.com", view_mode="simple")
    client = client_for("simple@example.com")
    found = client.get("/api/v1/home/start").json()
    assert found["fixed"] is True and found["kinds"] == [] and found["widgets"]
    refused = client.put("/api/v1/home/layout", {"widgets": []}, content_type="application/json")
    assert refused.status_code == 409
    assert client.post("/api/v1/home/widgets", {"type": "today"}, content_type="application/json").status_code == 409
    assert client.put("/api/v1/home/phone-order", {"ids": []}, content_type="application/json").status_code == 409
    assert client.get("/api/v1/home/start").json()["widgets"] == found["widgets"]


def test_the_settings_of_a_widget_over_the_api_are_checked_like_the_form(alice, make_user):
    synthetic_days(alice)
    client = client_for("alice@example.com")
    found = client.get("/api/v1/home/start").json()
    options = found["options"]
    assert options["periods"] == [30, 90, 180, 365] and options["chart_kinds"] and options["entries"]
    assert {c["value"] for c in options["concepts"]} >= {PULSE}
    widget = next(w for w in found["widgets"] if w["type"] == "value")
    assert set(widget["settings"]) == {"code", "days"}

    def put(wid, settings, who=client):
        return who.put(f"/api/v1/home/widgets/{wid}/settings", {"settings": settings}, content_type="application/json")

    def stored():
        return next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["id"] == widget["id"])

    assert put(widget["id"], {"code": PULSE, "days": 30}).json() == {"id": widget["id"]}
    now = stored()
    assert now["settings"] == {"code": PULSE, "days": 30} and now["body"]["days"] == 30 and now["title"] == "Ruhepuls"
    # a value the person has no data for, a period that is not offered, a key of another kind: checked away
    put(widget["id"], {"code": "loinc:no-such", "days": 31, "count": 99, "x": 5})
    now = stored()
    assert (
        now["settings"]["days"] == 90
        and now["settings"]["code"] != "loinc:no-such"
        and set(now["settings"]) == {"code", "days"}
    )
    assert (now["x"], now["y"]) == (widget["x"], widget["y"])  # settings never move a widget
    assert put("w99999", {"days": 30}).status_code == 404
    make_user("bob@example.com")
    assert put(widget["id"], {"days": 30}, who=client_for("bob@example.com")).status_code in (200, 404)
    assert stored()["settings"]["days"] == 90  # whatever bob has under this id, alice's widget is untouched
    assert put(widget["id"], "x").status_code == 422


def test_the_start_carries_the_way_around_and_what_is_new(alice, settings):
    settings.KINDLY_BETA = True
    client = client_for("alice@example.com")
    found = client.get("/api/v1/home/start").json()
    assert found["intro"] is True and found["early"] is None
    assert found["news"]["version"] and found["news"]["items"]
    client.cookies["kindly_nav_intro"] = "1"
    assert client.get("/api/v1/home/start").json()["intro"] is False
    settings.KINDLY_BETA = False
    assert client.get("/api/v1/home/start").json()["news"] is None


def test_charts_and_what_the_analyses_found(alice):
    from home import widgets as W
    from home.api import MOVED

    assert set(MOVED) == set(W.KINDS)  # every kind of the person's page has moved
    synthetic_days(alice)
    client = client_for("alice@example.com")
    client.get("/api/v1/analysis")
    work()
    client.get("/api/v1/analysis")
    found = _with_every_widget(client)
    page = json.dumps(found, ensure_ascii=False)
    by_type = {}
    for w in found["widgets"]:
        by_type.setdefault(w["type"], []).append(w)
    assert all(w["body"]["kind"] != "pending" for w in found["widgets"])

    # a chart: exactly what the page hands to the chart library, titled by its values
    charts = [w for w in by_type["chart"] if w["body"]["kind"] == "chart"]
    assert charts
    for w in charts:
        assert w["body"]["chart"]["type"] == w["settings"]["kind"] and w["body"]["periods"]
        assert w["title"] and w["title"] != "Diagramm"  # titled by its values
    board = by_type["board_chart"][0]
    if board["body"]["kind"] == "chart":  # a chart of the person's first analysis tab, with the way to the tab
        assert board["body"]["chart"]["type"] and board["body"]["foot"]["href"].startswith("/analysis/")
        assert board["body"]["foot"]["label"] in page
    else:
        assert board["body"] == {"kind": "chart_missing", "why": "board"}

    normal = _body(found, "hrv")
    if normal["name"]:
        assert normal["text"] in page and normal["chart"]["type"] == "band" and normal["href"].startswith("/")
    else:
        assert normal["chart"] is None

    connections = _body(found, "connections")
    assert connections["href"] == reverse("analysis:index")
    for row in connections["rows"]:  # the analyses' own template, as on the page
        assert "<strong>" in row and 'class="strength' in row and "<script" not in row
        assert row.split("</strong>")[0].split("<strong>")[1] in page

    assert _body(found, "analysis")["heading"] is None  # no analysis of their own yet


def test_the_shell_of_the_start_page_brings_the_chart_library_and_its_texts(alice):
    client = client_for("alice@example.com")
    page = start_page(client)
    assert "js/chartkit" in page and "js/boardcharts" in page and "data-tooltip" in page and "data-no-values=" in page
    assert page.index("js/boardcharts") < page.index('type="module"')  # there before the app draws
    assert "style=" not in page.split("<main", 1)[1]
    nights = client.get(reverse("health:nights")).content.decode()
    # only pages that draw charts load it; the chat keeps its address for its first chart (assistant.js: withCharts)
    assert not __import__("re").search(r"<script[^>]*js/boardcharts", nights)


def test_the_hub_pages_are_the_apps_and_their_tiles_follow_what_is_switched_on(make_user):
    make_user("alice@example.com", modules=["diary", "meds"])
    client = client_for("alice@example.com")
    for name in ("entry", "themes"):
        page = client.get(reverse(name)).content.decode()
        assert 'id="app"' in page and f'"frame": "{name}"' in page
    hub = client.get("/api/v1/home/entry").json()
    tiles = [tile for group in hub["groups"] for tile in group["tiles"]]
    hrefs = [tile["href"] for tile in tiles]
    assert (
        reverse("mind:diary") in hrefs
        and reverse("meds:index") + "#today" in hrefs
        and reverse("women:index") + "#day" not in hrefs
    )
    assert all(tile["title"] and tile["text"] and tile["icon"] for tile in tiles)
    assert reverse("sources:upload", args=["apple_health"]) not in hrefs  # a source of files: switched on by hand
    assert reverse("sources:upload", args=["resmed"]) not in hrefs  # without the module "cpap" (ADR-0166)
    assert hub["modules"] == reverse("modules:index")
    assert client.get("/api/v1/home/topics").json()["modules"] == reverse("modules:index")
    assert Client().get("/api/v1/home/entry").status_code == 401


def test_one_topic_alone_still_leads_straight_to_its_page(make_user):
    make_user("pia@example.com", modules=["diary", "pain"])
    client = client_for("pia@example.com")
    topics = client.get("/api/v1/home/topics").json()["tiles"]
    answer = client.get(reverse("themes"))
    if len(topics) == 1:
        assert answer.status_code == 302 and answer.url == topics[0]["href"]
    else:
        assert answer.status_code == 200


def test_notes_for_the_next_session_over_the_api(make_user):
    from core.rls import subject_context
    from sharing.models import ShareNote
    from test_careplan import _share

    alice = make_user("alice@example.com")
    doc = make_user("doc@example.com", kind="professional")
    doc.profession, doc.first_name, doc.review = "doctor", "Dr. Synthetic", "approved"
    doc.save()
    share = _share(alice, doc)
    client = client_for("alice@example.com")
    people = client.get("/api/v1/home/people").json()
    assert people["note_targets"][0]["share"] == share.pk and people["notes"] == []
    assert people["shares"][0]["who"] and people["shares"][0]["areas"] and people["sharing"] == reverse("sharing:index")

    def leave(body, who=client):
        return who.post("/api/v1/sharing/notes", body, content_type="application/json")

    empty = leave({"share": share.pk, "text": "  "}).json()
    assert empty["saved"] is False and empty["said"][0]["level"] == "error"
    stored = leave({"share": share.pk, "text": "Synthetic topic for the session"}).json()
    assert stored["saved"] is True and stored["said"][0]["level"] == "success"
    with subject_context(alice.subject_id):
        note = ShareNote.objects.get()
        assert "Synthetic" not in str(note.box)  # encrypted
    shown = client.get("/api/v1/home/people").json()["notes"]
    assert [n["text"] for n in shown] == ["Synthetic topic for the session"] and shown[0]["id"] == note.pk
    # only to one's own shares, and only one's own notes can be taken back
    make_user("bob@example.com")
    stranger = client_for("bob@example.com")
    assert leave({"share": share.pk, "text": "not mine"}, who=stranger).json()["saved"] is False
    assert stranger.delete(f"/api/v1/sharing/notes/{note.pk}").status_code == 404
    assert client.delete(f"/api/v1/sharing/notes/{note.pk}").json()["saved"] is True
    assert client.get("/api/v1/home/people").json()["notes"] == []
    assert leave({"share": "x", "text": "y"}).status_code == 422


def test_the_training_load_comes_with_its_sentence(alice):
    from datetime import datetime
    from types import SimpleNamespace

    from core.rls import subject_context
    from health import own

    today = timezone.localdate()
    with subject_context(alice.subject_id):
        for i in range(1, 30):
            moment = datetime.combine(today - timedelta(days=i), datetime.min.time().replace(hour=18))
            own.save(
                SimpleNamespace(user=alice),
                "training",
                {"kindly:training.duration": 45 + i % 3 * 10},
                moment,
                warn=False,
            )
    load = client_for("alice@example.com").get("/api/v1/health/trainings").json()["load"]
    assert (
        load
        and load["by_minutes"] is True
        and load["form"] == pytest.approx(load["fitness"] - load["fatigue"], abs=0.11)
    )
    assert load["words"].endswith(".") and load["chart"]["ctl"].count(",") > 10  # the sentence and the curve


def test_the_quick_entry_offers_the_frequent_first_and_acute_complaints_with_its_module():
    """request, 2026-12-12: the long list was hard to use, and there were no symptoms."""
    from django.utils import translation

    from health.models import catalogue
    from home.views import _entry_options

    with translation.override("de"):
        groups = _entry_options(catalogue(), {"illness"})
        first_label, first = groups[0]
        values = [v for v, _label in first]
        assert str(first_label) == "Häufig" and values[:3] == ["body", "illness", "pressure"]
        assert "loinc:8310-5" in values and "lab" in values  # temperature, a laboratory value
        later = [v for _g, items in groups[1:] for v, _l in items]
        assert "loinc:29463-7" not in later and "loinc:8480-6" not in later  # not twice
        assert "illness" not in [v for v, _l in _entry_options(catalogue(), set())[0][1]]  # module off: not offered


@pytest.mark.django_db
def test_blood_pressure_and_acute_complaints_as_quick_entries(make_user):
    from home import views

    user = make_user("qe@example.com", modules=["illness"])
    ctx = {"concepts": __import__("health.models", fromlist=["catalogue"]).catalogue(), "user": user}
    pressure = views._quick_entry({"s": {"entry": "pressure"}}, ctx)
    assert [code for code, _n, _u in pressure["fields"]] == ["loinc:8480-6", "loinc:8462-4"]
    assert views._quick_entry({"s": {"entry": "illness"}}, ctx)["entry"] == "illness"
