"""
The start page (ADR-0024): widgets on a grid, checked layouts, quick entry,
isolation. All data is synthetic.
"""

import pytest
from django.urls import reverse

from conftest import PASSWORD, start_page
from core.rls import ensure_subject, subject_context
from health.models import Observation
from home import widgets as W
from home.models import HomeLayout
from test_analysis import client_for, synthetic_days, work

pytestmark = pytest.mark.django_db

CHOICES = {
    "concepts": {"loinc:40443-4", "kindly:cpap.ahi"},
    "features": {"obs:loinc:40443-4", "obs:kindly:cpap.ahi"},
    "boards": {7: ["c1", "c2"]},
    "default_values": ["loinc:40443-4"],
    "default_chart": ["obs:loinc:40443-4"],
}


def test_a_layout_is_checked_and_never_overlaps():
    widgets = W.clean(
        [
            {"id": "w1", "type": "value", "x": 0, "y": 0, "w": 3, "h": 2, "s": {"code": "loinc:40443-4", "days": 30}},
            {"id": "w2", "type": "value", "x": 2, "y": 0, "w": 3, "h": 2, "s": {"code": "secret:code"}},  # overlaps w1
            {
                "id": "w3",
                "type": "chart",
                "x": 11,
                "y": 50,
                "w": 99,
                "h": 1,
                "s": {"codes": ["obs:x", "obs:loinc:40443-4"]},
            },
            {"id": "w1", "type": "board_chart", "x": 0, "y": 9, "s": {"board": 99, "chart": "c9"}},  # duplicate id
            {"id": "<b>", "type": "evil"},
        ],
        CHOICES,
    )
    assert sorted(w["type"] for w in widgets) == ["board_chart", "chart", "value", "value"]
    by_id = {w["id"]: w for w in widgets}
    first, second, chart = by_id["w1"], by_id["w2"], by_id["w3"]
    board = next(w for w in widgets if w["type"] == "board_chart")
    assert first["s"] == {"code": "loinc:40443-4", "days": 30}
    assert second["s"]["code"] == "loinc:40443-4" and second["y"] == 2  # unknown code replaced, moved below w1
    assert chart["w"] == 12 and chart["x"] == 0 and chart["h"] == 3 and chart["s"]["codes"] == ["obs:loinc:40443-4"]
    assert chart["y"] >= 4  # below the two values
    assert board["id"] != "w1" and board["s"] == {"board": 7, "chart": "c1"}
    for a in widgets:
        for b in widgets:
            assert a is b or not W._overlaps(a, b)


def test_a_new_widget_goes_on_top():
    widgets = W.defaults(CHOICES)
    added = W.add(widgets, "sources", CHOICES)
    new = next(w for w in added if w["id"] == W.newest(added))
    assert (new["x"], new["y"], new["type"]) == (0, 0, "sources")
    assert len(added) == len(widgets) + 1


@pytest.fixture
def alice(make_user):
    user = make_user("alice@example.com")
    ensure_subject(user.subject_id)
    return user


@pytest.fixture
def bob(make_user):
    user = make_user("bob@example.com")
    ensure_subject(user.subject_id)
    return user


def test_the_start_page_shows_every_kind_of_widget(alice):
    synthetic_days(alice)
    client = client_for("alice@example.com")
    client.get("/api/v1/analysis")
    work()
    client.get("/api/v1/analysis")  # the starting tabs
    page = start_page(client)
    assert 'id="app"' in page and "home.js" not in page and "Ruhepuls" in page  # the app's page (ADR-0162)
    # ADR-0071: a statement of the day, the values in words against the usual range, no median, no arrows
    assert '"statement": {"overall"' in page and "üblichen Bereich" in page
    assert "deinem Median" not in page and "Nimm dir, was dir guttut" not in page
    assert '"sentence": "Ruhepuls: ' in page  # the whole assessment for screen readers
    assert '"intro": true' in page  # "Where to find what": explained once, closed in the browser
    for kind in W.KINDS:
        client.post(reverse("home:add"), {"type": kind})
    found = client.get("/api/v1/home/start").json()
    assert {w["type"] for w in found["widgets"]} == set(W.KINDS)
    assert any(w["body"].get("chart", {}).get("type") == "line" for w in found["widgets"])
    shares = next(w for w in found["widgets"] if w["type"] == "shares")["body"]
    assert shares["mine"] == [] and shares["href"] == reverse("sharing:index")  # the app writes the words around
    entry = next(w for w in found["widgets"] if w["type"] == "quick_entry")["body"]
    assert {"code": "loinc:29463-7", "name": "Körpergewicht", "unit": "kg"} in entry["fields"]


def test_moving_and_resizing_is_stored_checked(alice):
    synthetic_days(alice, days=10)
    client = client_for("alice@example.com")
    client.get("/api/v1/home/start")
    with subject_context(alice.subject_id):
        widgets = HomeLayout.objects.get().widgets
    first, second = widgets[0], widgets[1]
    sent = [{**w} for w in widgets]
    sent[1].update(
        x=first["x"], y=first["y"], type="evil", s={"code": "secret"}
    )  # onto the first; type and settings ignored
    sent = [w for w in sent if w["id"] != widgets[-1]["id"]]  # the last one removed
    answer = client.post(reverse("home:save"), {"widgets": sent}, content_type="application/json").json()
    stored = {w["id"]: w for w in answer["widgets"]}
    assert widgets[-1]["id"] not in stored
    assert stored[second["id"]]["type"] == second["type"] and stored[second["id"]]["s"] == second["s"]
    assert not W._overlaps(stored[first["id"]], stored[second["id"]])
    assert client.post(reverse("home:save"), "x", content_type="application/json").status_code == 400


def test_settings_and_quick_entry(alice):
    synthetic_days(alice, days=10)
    client = client_for("alice@example.com")
    client.post(reverse("home:add"), {"type": "quick_entry"})
    with subject_context(alice.subject_id):
        entry = [w for w in HomeLayout.objects.get().widgets if w["type"] == "quick_entry"][-1]
    client.post(reverse("home:settings", args=[entry["id"]]), {"entry": "lab"})
    with subject_context(alice.subject_id):
        entry = [w for w in HomeLayout.objects.get().widgets if w["id"] == entry["id"]][0]
    assert entry["s"] == {"entry": "lab"}

    client.post(
        reverse("home:entry"), {"entry": "body", "loinc:29463-7": "81,4", "loinc:41982-0": "", "day": "2026-03-01"}
    )
    client.post(reverse("home:entry"), {"entry": "lab", "concept": "loinc:4548-4", "value": "5,4", "day": "2026-03-01"})
    response = client.post(reverse("home:entry"), {"entry": "body", "loinc:29463-7": "900"}, follow=True)
    assert "plausibel" in response.content.decode()
    with subject_context(alice.subject_id):
        weights = list(Observation.objects.filter(concept_id="loinc:29463-7").values_list("value", "provenance", "day"))
        lab = list(Observation.objects.filter(concept_id="loinc:4548-4").values_list("value", "provenance"))
    assert [(w, p, d.isoformat()) for w, p, d in weights] == [(81.4, "self", "2026-03-01")]
    assert lab == [(5.4, "lab")]


def test_people_see_only_their_own_start_page(alice, bob):
    client_for("alice@example.com").get("/api/v1/home/start")
    other = client_for("bob@example.com")
    other.get("/api/v1/home/start")
    with subject_context(bob.subject_id):
        assert HomeLayout.objects.count() == 1
    with subject_context(alice.subject_id):
        alice_widgets = HomeLayout.objects.get().widgets
    if alice_widgets:  # bob cannot change alice's widgets by their ids: they are not his
        other.post(reverse("home:settings", args=[alice_widgets[0]["id"]]), {"count": "2"})
    with subject_context(alice.subject_id):
        assert HomeLayout.objects.get().widgets == alice_widgets


def test_export_contains_the_start_page(alice):
    client = client_for("alice@example.com")
    client.get("/api/v1/home/start")
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    from conftest import exported

    data, _ = exported(client, alice)
    assert "widgets" in data["home_layout"][0]


def test_every_chart_kind_and_analysis_as_a_widget(alice):
    synthetic_days(alice)
    client = client_for("alice@example.com")
    client.get("/api/v1/analysis")  # the daily analyses
    assert (
        client.post(
            reverse("analysis:new", args=["association"]),
            {"x": "obs:loinc:40443-4", "y": "obs:kindly:cpap.ahi", "max_lag": "1", "days": "0"},
        ).status_code
        == 302
    )
    work()
    client.get("/api/v1/home/start")
    for kind in ("chart", "trends", "hrv", "sleep_regularity", "analysis"):
        client.post(reverse("home:add"), {"type": kind})
    with subject_context(alice.subject_id):
        widgets = HomeLayout.objects.get().widgets
    chart = [w for w in widgets if w["type"] == "chart"][-1]
    analysis = [w for w in widgets if w["type"] == "analysis"][-1]
    assert analysis["s"]["run"] is not None  # the own analysis, chosen by default
    for kind in W.CHART_KINDS:
        client.post(
            reverse("home:settings", args=[chart["id"]]),
            {
                "kind": kind,
                "codes": ["obs:loinc:40443-4", "obs:kindly:cpap.ahi"],
                "days": "90",
                "smooth": "1",
                "ma": ["7", "28", "90"],
                "trend": "on",
                "group": "month",
                "lag": "1",
            },
        )
        widgets = client.get("/api/v1/home/start").json()["widgets"]
        shown = next(w for w in widgets if w["id"] == chart["id"])["body"]
        assert shown["kind"] == "chart" and shown["chart"]["type"] == kind
        if kind == "line":
            assert shown["chart"]["ma"] == [7, 28] and shown["chart"]["trend"] is True
    with subject_context(alice.subject_id):
        stored = [w for w in HomeLayout.objects.get().widgets if w["id"] == chart["id"]][0]["s"]
    assert stored["group"] == "month" and stored["lag"] == 1 and stored["kind"] == "table"
    page = start_page(client)
    assert '"kind": "analysis", "heading": "' in page and "Ruhepuls" in page
    assert "Trends" in page and "Schlafregelmäßigkeit" in page
    client.post(reverse("home:settings", args=[analysis["id"]]), {"run": "999999"})
    with subject_context(alice.subject_id):
        stored = [w for w in HomeLayout.objects.get().widgets if w["id"] == analysis["id"]][0]["s"]
    assert stored["run"] != 999999  # only own analyses


def test_new_person_gets_the_normal_range_widget():
    """Before the analysis features exist, the stored values decide (ADR-0028)."""
    from home import widgets as W

    choices = {
        "concepts": {"loinc:40443-4"},
        "features": set(),
        "boards": {},
        "runs": [],
        "default_values": [],
        "default_chart": [],
    }
    assert "hrv" in [w["type"] for w in W.defaults(choices)]
    choices["concepts"] = {"loinc:41950-7"}
    assert "hrv" not in [w["type"] for w in W.defaults(choices)]


def test_a_new_widget_comes_on_top_with_a_message(alice):
    client = client_for("alice@example.com")
    client.get("/api/v1/home/start")
    answer = client.post(reverse("home:add"), {"type": "checkin"})
    with subject_context(alice.subject_id):
        widgets = HomeLayout.objects.get().widgets
    new = W.newest(widgets)
    assert answer.url.endswith(f"?edit=1&added={new}")
    assert next(w for w in widgets if w["id"] == new)["y"] == 0  # visible at once, the rest moved down
    page = client.get(answer.url).content.decode()  # the old form's way back: the shell shows the message
    assert "oben auf deiner Seite" in page or "at the top of your page" in page
    added = client.post("/api/v1/home/widgets", {"type": "checkin"}, content_type="application/json").json()
    assert added["id"] != new  # the app's way: the answer names the new widget, the app marks it


def test_kind_feedback_from_the_own_values(alice):
    """ADR-0093: the card of the day, the weekly review, the note after an entry; all from numbers."""
    from datetime import datetime, timedelta
    from types import SimpleNamespace

    from django.utils import timezone

    from health import own, review

    request = SimpleNamespace(user=alice)
    today = timezone.localdate()
    with subject_context(alice.subject_id):
        for i in range(1, 15):
            day = today - timedelta(days=i)
            this_week = i <= 7
            moment = datetime.combine(day, datetime.min.time().replace(hour=8))
            own.save(request, "sleep", {"loinc:93832-4": 7.3 if this_week else 6.5}, moment, warn=False)
            own.save(request, "vitals", {"loinc:40443-4": 60 if this_week else 56}, moment, warn=False)
        found = review.changes(alice.subject_id)
        assert [(f["code"], f["good"]) for f in found] == [("loinc:40443-4", False), ("loinc:93832-4", True)] or {
            (f["code"], f["good"]) for f in found
        } == {("loinc:40443-4", False), ("loinc:93832-4", True)}
        sleep = next(f for f in found if f["code"] == "loinc:93832-4")
        assert "48" in sleep["text"]  # 0.8 h longer: 48 minutes
        assert review.day_card(alice.subject_id, found=found) == sleep["text"]  # only the good on the card
        week = review.week(alice.subject_id, found=found)
        assert [f["code"] for f in week["watch"]] == ["loinc:40443-4"] and [f["code"] for f in week["good"]] == [
            "loinc:93832-4"
        ]
        assert not hasattr(review, "saved_note")  # no count of days after saving (ADR-0110)
    client = client_for("alice@example.com")
    found = client.get("/api/v1/home/start").json()
    assert found["day_card"] and "48" in found["day_card"]
    client.post(reverse("home:add"), {"type": "week_review"})
    found = client.get("/api/v1/home/start").json()
    review_widget = next(w for w in found["widgets"] if w["type"] == "week_review")["body"]
    assert len(review_widget["watch"]) == 1 and len(review_widget["good"]) == 1


def test_one_slider_per_widget_in_steps_of_five_with_examples(alice):
    """request, 2026-12-07: single widgets, steps of 5, DBT colours for tension, examples for each step."""
    from mind.anchors import SCALES, STEP

    for key, (examples, _scheme) in SCALES.items():
        assert sorted(examples) == list(range(0, 101, STEP)), key
        assert all(1 <= len(texts) <= 3 for texts in examples.values()), key
    client = client_for("alice@example.com")
    client.get("/api/v1/home/start")
    with subject_context(alice.subject_id):
        layout = HomeLayout.objects.get()
        layout.widgets = [*layout.widgets, {"id": "w90", "type": "checkin", "x": 0, "y": 40, "w": 6, "h": 4, "s": {}}]
        layout.save()
    client.get("/api/v1/home/start")  # the page is asked for: old layouts are repaired then
    with subject_context(alice.subject_id):
        sliders = [w for w in HomeLayout.objects.get().widgets if w["type"] == "checkin"]
    assert len(sliders) >= 2 and len({w["s"]["scale"] for w in sliders}) == len(sliders)  # one per slider
    found = client.get("/api/v1/home/start").json()
    scales = [s for w in found["widgets"] if w["type"] == "checkin" for s in w["body"]["scales"]]
    assert len(scales) >= 2 and "scheme" not in scales[0]  # one colour (ADR-0110)
    assert all(sorted(int(step) for step in s["examples"]) == list(range(0, 101, STEP)) for s in scales)
