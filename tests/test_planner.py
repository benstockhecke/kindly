"""
Calendar and "Psyche" (ADR-0045): the week plan with appointments, routines
and activities; suggestions wait for the person; Psyche's overview, tabs per
topic and the old addresses. All values synthetic.
"""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, calendar_week, start_page, switch_on, topic_page
from core.rls import subject_context
from planner.models import PlanEntry
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def test_entries_and_weekly_routines(client, alice):
    today = timezone.localdate()
    client.post(
        reverse("planner:week"),
        {
            "action": "add",
            "title": "Synthetic therapy",
            "day": today.isoformat(),
            "start": "10:00",
            "end": "10:50",
            "kind": "appointment",
        },
    )
    client.post(
        reverse("planner:week"),
        {"action": "add", "title": "Synthetic walk", "day": today.isoformat(), "kind": "routine", "weekly": "on"},
    )
    with subject_context(alice.subject_id):
        assert "Synthetic" not in str(list(PlanEntry.objects.values_list("box", flat=True)))  # encrypted
    assert b'id="app"' in client.get(reverse("planner:week")).content  # the calendar is a page of the app (ADR-0162)
    page = calendar_week(client)
    assert "Synthetic therapy" in page and "10:00–10:50" in page and "Synthetic walk" in page
    following = calendar_week(client, w=1)
    assert "Synthetic walk" in following and "Synthetic therapy" not in following  # the routine repeats


def test_a_suggestion_waits_for_the_person(client, alice):
    from core import notes

    with subject_context(alice.subject_id):
        entry = PlanEntry(
            subject_id=alice.subject_id,
            day=timezone.localdate(),
            kind="activity",
            origin="professional",
            status="suggested",
        )
        entry.box = notes.encrypt(
            {"title": "Synthetic suggestion", "note": ""}, subject_id=alice.subject_id, ref=f"plan-{entry.uid}"
        )
        entry.save()
    page = calendar_week(client)
    assert "Synthetic suggestion" in page and '"suggested": 1' in page and '"editable": false' in page
    client.post(reverse("planner:week"), {"action": "accept", "uid": str(entry.uid)})
    with subject_context(alice.subject_id):
        assert PlanEntry.objects.get().status == "planned"


def test_activities_of_the_topic_appear_in_the_week(client, alice):
    switch_on(client, "activation")
    client.post(
        reverse("mind:activities"),
        {"action": "plan", "title": "Synthetic plan", "day": (timezone.localdate() + timedelta(days=0)).isoformat()},
    )
    assert "Synthetic plan" in calendar_week(client)


def test_places_tabs_and_old_addresses(client, alice):
    """ADR-0059: the diary's course under History, the tools under Help, the
    old addresses lead to their new places."""
    assert client.get(reverse("mind:overview")).url == reverse("mind:history")
    history = client.get(reverse("mind:history")).content.decode()
    assert 'class="hub-tabs"' in history and reverse("health:index") in history
    assert reverse("mind:skills") not in client.get(reverse("themes"), follow=True).content.decode()
    assert reverse("mind:skills") not in str(client.get("/api/v1/home/topics").json())
    switch_on(client, "tension")
    topic = topic_page(client, "tension")  # My topics (ADR-0067)
    assert reverse("mind:skills") in topic and reverse("mind:breathe") in topic
    assert reverse("mind:crisis") in topic  # the crisis module of the test account
    assert client.get("/diary/skills/").url == reverse("mind:skills")
    assert client.get("/diary/").url == reverse("mind:diary")
    home = start_page(client)
    assert reverse("planner:week") in home and reverse("entry") in home and reverse("people") in home


def test_the_grid_like_a_calendar_app(client, alice):
    today = timezone.localdate()
    for title, start, end in (
        ("Synthetic A", "09:00", "11:00"),
        ("Synthetic B", "10:00", "10:30"),
        ("Synthetic C", "10:30", "12:00"),
    ):
        client.post(
            reverse("planner:week"),
            {
                "action": "add",
                "title": title,
                "day": today.isoformat(),
                "start": start,
                "end": end,
                "kind": "appointment",
            },
        )
    client.post(reverse("planner:week"), {"action": "add", "title": "Synthetic all day", "day": today.isoformat()})
    week = client.get("/api/v1/calendar", {"d": today.isoformat()}).json()
    assert len(week["days"]) == 7 and week["offset"] == 0 and (week["first"], week["last"]) == (360, 1320)
    [day] = [d for d in week["days"] if d["today"]]
    assert [i["title"] for i in day["items"] if i["begin"] is None] == ["Synthetic all day"]
    lanes = {
        i["title"]: (i["lane"], i["lanes"], i["begin"], i["finish"]) for i in day["items"] if i["begin"] is not None
    }
    assert lanes["Synthetic A"] == (0, 2, 540, 660)  # overlapping ones side by side
    assert lanes["Synthetic B"][0] == 1 and lanes["Synthetic C"][0] == 1  # C takes B's lane after B ends
    assert b'id="app"' in client.get(reverse("planner:week"), {"view": "week"}).content  # the app lays it out


def test_change_and_drag_an_entry(client, alice):
    today = timezone.localdate()
    client.post(
        reverse("planner:week"),
        {
            "action": "add",
            "title": "Synthetic call",
            "day": today.isoformat(),
            "start": "09:00",
            "end": "09:45",
            "kind": "other",
        },
    )
    with subject_context(alice.subject_id):
        uid = PlanEntry.objects.get().uid
    [shown] = [i for d in client.get("/api/v1/calendar").json()["days"] for i in d["items"]]
    assert shown["uid"] == str(uid) and shown["editable"] and shown["entry_day"] == today.isoformat()
    client.post(
        reverse("planner:week"),
        {
            "action": "edit",
            "uid": str(uid),
            "title": "Synthetic call 2",
            "day": today.isoformat(),
            "start": "10:00",
            "end": "09:00",
        },
    )
    with subject_context(alice.subject_id):
        assert PlanEntry.objects.get().start.hour == 9  # end before start: not saved
    client.post(
        reverse("planner:week"),
        {
            "action": "edit",
            "uid": str(uid),
            "title": "Synthetic call 2",
            "day": today.isoformat(),
            "start": "10:00",
            "end": "10:30",
        },
    )
    tomorrow = today + timedelta(days=1)
    client.post(
        reverse("planner:week"),
        {
            "action": "move",
            "uid": str(uid),
            "from_day": today.isoformat(),
            "day": tomorrow.isoformat(),
            "start": "14:15",
        },
    )
    with subject_context(alice.subject_id):
        entry = PlanEntry.objects.get()
    assert (entry.day, entry.start.strftime("%H:%M"), entry.end.strftime("%H:%M")) == (tomorrow, "14:15", "14:45")
    assert "Synthetic call 2" in calendar_week(client, d=tomorrow.isoformat())


def test_a_dragged_routine_keeps_its_weeks(client, alice):
    monday = timezone.localdate() - timedelta(days=timezone.localdate().weekday())
    client.post(
        reverse("planner:week"),
        {"action": "add", "title": "Synthetic routine", "day": monday.isoformat(), "start": "08:00", "weekly": "on"},
    )
    with subject_context(alice.subject_id):
        uid = PlanEntry.objects.get().uid
    shown = monday + timedelta(weeks=2)  # dragged in a later week, from Monday to Wednesday
    client.post(
        reverse("planner:week"),
        {
            "action": "move",
            "uid": str(uid),
            "from_day": shown.isoformat(),
            "day": (shown + timedelta(days=2)).isoformat(),
            "start": "07:30",
        },
    )
    with subject_context(alice.subject_id):
        entry = PlanEntry.objects.get()
    assert entry.day == monday + timedelta(days=2) and entry.end is None


# --- Suggestions from a professional (ADR-0046) ------------------------------------------------------


@pytest.fixture
def doc(make_user):
    user = make_user("doc@example.com", kind="professional")
    user.profession, user.first_name = "psychotherapist", "Dr. Synthetic Weber"
    user.review = "approved"
    user.save()
    return user


def _share(alice, doc, items):
    from conftest import db_role
    from sharing.models import Share

    with db_role("kindly_owner"), subject_context(alice.subject_id):
        return Share.objects.create(
            subject_id=alice.subject_id,
            grantee_id=doc.subject_id,
            grantee_hmac="0" * 64,
            label="Synthetic",
            role="therapist",
            domains=["mind"],
            items=items,
            consent_version="share-consent/1",
        )


def _suggest(doc_client, share, title, **extra):
    return doc_client.post(
        reverse("care:suggest_plan", args=[share.pk]),
        {"title": title, "day": timezone.localdate().isoformat(), "kind": "activity", **extra},
    )


def test_suggestions_only_when_the_share_allows_them(client, alice, doc):
    from sharing.context import viewing

    share = _share(alice, doc, ["values"])
    doc_client = signed_in("doc@example.com")
    assert "Vorschläge für den Kalender" not in doc_client.get(reverse("care:person", args=[share.pk])).content.decode()
    _suggest(doc_client, share, "Synthetic walk")
    with subject_context(alice.subject_id):
        assert not PlanEntry.objects.exists()
    # and the database refuses it too, whatever the code does
    from django.db import ProgrammingError

    from core import notes

    with subject_context(doc.subject_id), viewing(alice.subject_id):
        entry = PlanEntry(
            subject_id=alice.subject_id,
            day=timezone.localdate(),
            origin="professional",
            suggested_by=doc.subject_id,
            status="suggested",
        )
        entry.box = notes.encrypt({"title": "x", "note": ""}, subject_id=alice.subject_id, ref=f"plan-{entry.uid}")
        with pytest.raises(ProgrammingError):
            from django.db import transaction

            with transaction.atomic(using="data"):
                entry.save()


def test_a_professional_suggests_and_the_person_decides(client, alice, doc):
    from sharing.context import viewing

    client.post(
        reverse("planner:week"),
        {"action": "add", "title": "Synthetic private", "day": timezone.localdate().isoformat()},
    )
    share = _share(alice, doc, ["values", "suggest_plan"])
    doc_client = signed_in("doc@example.com")
    _suggest(doc_client, share, "Synthetic walk", start="16:00", end="16:30", note="Synthetic note")
    _suggest(doc_client, share, "Synthetic call")
    page = doc_client.get(reverse("care:person", args=[share.pk]) + "?tab=plan").content.decode()
    assert "Synthetic walk" in page and "wartet" in page and "Synthetic private" not in page  # only their own
    with subject_context(doc.subject_id), viewing(alice.subject_id):
        assert PlanEntry.objects.filter(subject_id=alice.subject_id).count() == 2  # the database agrees
    # the person: a notice, the suggestion with the name of who suggested it
    assert '"kind": "calendar", "count": 2' in start_page(client)
    calendar = calendar_week(client)
    assert "Synthetic walk" in calendar and "Dr. Synthetic Weber" in calendar and "Synthetic note" in calendar
    with subject_context(alice.subject_id):
        entries = {notes_title(e): e for e in PlanEntry.objects.filter(origin="professional")}
    client.post(reverse("planner:week"), {"action": "accept", "uid": str(entries["Synthetic walk"].uid)})
    # accepted: no longer withdrawable; a waiting one is
    doc_client.post(
        reverse("care:suggest_plan", args=[share.pk]), {"action": "withdraw", "uid": str(entries["Synthetic walk"].uid)}
    )
    doc_client.post(
        reverse("care:suggest_plan", args=[share.pk]), {"action": "withdraw", "uid": str(entries["Synthetic call"].uid)}
    )
    with subject_context(alice.subject_id):
        left = {notes_title(e): e.status for e in PlanEntry.objects.filter(origin="professional")}
    assert left == {"Synthetic walk": "planned"}
    assert "angenommen" in doc_client.get(reverse("care:person", args=[share.pk]) + "?tab=plan").content.decode()


def notes_title(entry):
    from planner.entry import text

    return text(entry)["title"]


def test_the_permission_is_for_accounts_only():
    from sharing.views import _permissions

    assert _permissions({"suggest_plan": True}, "account") == ["suggest_plan"]
    assert _permissions({"suggest_plan": True}, "link") == []


def _rows(page: str) -> str:
    """The tabs and, if there is one, the second row of tabs."""
    found = page.split('class="hub-tabs"')[1].split("</nav>")[0]
    if 'class="sub-tabs"' in page:
        found += page.split('class="sub-tabs"')[1].split("</nav>")[0]
    return found


def test_values_history_and_plan_are_places_of_their_own(make_user):
    """ADR-0119 (request, 2026-12-08: "My data" (measured and entered), "Insights" and "Plan" in the main
    row; documents, medications, the report and the emergency card are records in the menu."""
    from test_sharing import signed_in

    make_user(
        "bob@example.com",
        modules=["diary", "goals", "analysis", "sleep", "training", "meds", "visit"],
        view_mode="full",
    )
    client = signed_in("bob@example.com")
    values = client.get(reverse("health:index")).content.decode()
    tabs = _rows(values)
    assert (
        reverse("health:nights") in tabs and reverse("mind:history") in tabs and reverse("analysis:index") not in tabs
    )
    goals = client.get(reverse("goals:index")).content.decode()
    tabs = _rows(goals)
    assert reverse("planner:week") in tabs and f'href="{reverse("goals:index")}" aria-current="page"' in tabs
    experiments = client.get(reverse("goals:experiments")).content.decode()
    tabs = _rows(experiments)
    assert reverse("analysis:index") in tabs and f'href="{reverse("goals:experiments")}" aria-current="page"' in tabs
    plan = client.get(reverse("planner:week")).content.decode()
    tabs = plan.split('class="hub-tabs"')[1].split("</nav>")[0]
    assert reverse("documents:index") not in tabs and reverse("meds:index") not in tabs
    records = client.get(reverse("documents:index")).content.decode()
    tabs = records.split('class="hub-tabs"')[1].split("</nav>")[0]
    assert reverse("visit:report") in tabs and reverse("meds:index") not in tabs  # medications: a place of their own
    assert reverse("meds:index") in plan.split('class="main-more-body"')[1].split("</details>")[0]  # ADR-0167
    more = plan.split('class="main-more-body"')[1].split("</details>")[0]
    assert reverse("documents:index") in more and reverse("people") in more
    profile = plan.split('class="profile-menu-body"')[1].split("</details>")[0]
    assert reverse("people") not in profile and reverse("meds:index") not in profile  # only the account (E1)
    main = plan.split('class="main-nav"')[1].split('class="main-more"')[0]  # the row, without "More"
    assert (
        reverse("people") not in main and reverse("health:index") in main and reverse("analysis:index") in main
    )  # "Insights" in the main row (ADR-0119)
    assert "tabs.js" in plan


def test_my_topics(make_user):
    """ADR-0067: a topic per life situation; one alone opens straight away,
    several give a choice; the bottom bar: Today, My topics, Enter, History."""
    from test_sharing import signed_in

    make_user("bob@example.com", modules=["diary", "pain", "meds", "visit"])
    client = signed_in("bob@example.com")
    assert client.get(reverse("themes")).url == reverse("theme_pain")
    page = topic_page(client, "pain")
    assert "Schmerz" in page and reverse("mind:diary") in page and reverse("meds:index") in page
    assert '"has_numbers": true, "numbers": []' in page  # the page then says: no values yet
    bar = page.split('class="tabbar"')[1].split("</nav>")[0]
    assert (
        bar.index(reverse("home"))
        < bar.index(reverse("themes"))
        < bar.index(reverse("entry"))
        < bar.index(reverse("health:index"))
    )
    assert reverse("planner:week") in bar.split("tabbar-more-body")[1]  # Plan under "more"
    make_user("carol@example.com", modules=["diary", "pain", "stress", "menopause", "sleep"])
    carol = signed_in("carol@example.com")
    choice = app_page(carol, "themes", "/api/v1/home/topics")
    assert reverse("theme_pain") in choice and reverse("mind:stress") in choice and reverse("women:index") in choice
    assert reverse("theme_sleep") not in choice  # the sleep package is not on as a whole
    stress = carol.get(reverse("mind:stress")).content.decode()
    tabs = stress.split('class="hub-tabs"')[1].split("</nav>")[0]
    assert 'aria-current="page"' in tabs.split(reverse("mind:stress"))[1][:40]
    assert carol.get(reverse("theme_tension")).url == reverse("themes")  # not one of hers


def test_my_values_have_a_tab_per_kind(make_user):
    """request, 2026-12-07: what was measured is a place of its own, a tab per kind."""
    from test_sharing import signed_in

    make_user("dora@example.com", modules=["diary", "sleep", "training", "questionnaires", "goals"])
    client = signed_in("dora@example.com")
    nights = client.get(reverse("health:nights")).content.decode()
    tabs = _rows(nights)
    assert reverse("health:index") in tabs and reverse("health:trainings") in tabs
    assert f'href="{reverse("health:nights")}" aria-current="page"' in tabs
    entries = client.get(reverse("questionnaires:index")).content.decode()
    assert reverse("mind:history") in _rows(entries)


def test_my_entries_hold_every_own_entry(make_user):
    """request, 2026-12-05: "Meine Einträge" should hold all manual entries, not
    only the diary."""
    from test_sharing import signed_in

    make_user("erik@example.com", modules=["diary", "meds", "stress", "mindfulness"])
    client = signed_in("erik@example.com")
    today = timezone.localdate().isoformat()
    client.post(
        reverse("health:own"),
        {"area": "vitals", "vitals-day": today, "vitals-time": "08:00", "vitals-loinc:40443-4": "57"},
    )
    client.post(reverse("mind:moment"), {"general.mood": "63", "general.mood_set": "1"})
    client.post(reverse("mind:calm_exercise", args=["slow"]), {"minutes": "5", "before": "6", "after": "3"})
    client.post(
        reverse("meds:index"),
        {"action": "add", "name": "Synthetamol", "strength": "5 mg", "form": "tablet", "as_needed": "on"},
    )
    page = app_page(client, "health:entries", "/api/v1/health/entries")
    assert "Ruhepuls 57" in page and "Langsam atmen" in page and "Stimmung 63" in page
    tabs = _rows(page)
    assert f'href="{reverse("health:entries")}" aria-current="page"' in tabs and reverse("mind:history") in tabs
    only = client.get("/api/v1/health/entries?kind=exercise").json()
    assert only["kind"] == "exercise" and len(only["kinds"]) > 1
    texts = [row["text"] for day in only["days"] for row in day["rows"]]
    assert any("Langsam atmen" in text for text in texts) and not any("Ruhepuls 57" in text for text in texts)
    assert client.get("/api/v1/health/entries?kind=no-such").json()["kind"] is None
    assert client.get("/api/v1/health/entries?until=soon").status_code == 422


def test_the_diary_has_no_third_row(make_user):
    """request, 2026-12-05: under History the diary had its own row "Today ·
    Course · Weekly card"; entering goes through "+ Enter"."""
    from test_sharing import signed_in

    make_user("fay@example.com", modules=["diary"])
    client = signed_in("fay@example.com")
    for name in ("mind:history", "mind:week", "mind:diary"):
        assert 'class="diary-nav' not in client.get(reverse(name)).content.decode()
    week = client.get(reverse("mind:week")).content.decode()
    tabs = _rows(week)
    assert (
        f'href="{reverse("mind:week")}" aria-current="page"' in tabs and f'href="{reverse("mind:diary")}"' not in tabs
    )


def test_the_calendar_over_the_api(client, alice, make_user):
    def send(method, path, body=None, who=client):
        return getattr(who, method)(f"/api/v1/calendar{path}", body or {}, content_type="application/json")

    today = timezone.localdate()
    assert send("post", "", {"title": "", "day": today.isoformat()}).json()["saved"] is False
    refused = send(
        "post", "", {"title": "Synthetic", "day": today.isoformat(), "start": "10:00", "end": "09:00"}
    ).json()
    assert refused["saved"] is False and refused["said"][0]["level"] == "error"
    added = send("post", "", {"title": "Synthetic call", "day": today.isoformat(), "start": "09:00", "end": "09:45"})
    assert added.json()["saved"] is True
    [item] = [i for d in client.get("/api/v1/calendar").json()["days"] for i in d["items"]]
    assert item["time"] == "09:00–09:45" and item["own"] and item["ics"] == reverse("planner:ics", args=[item["uid"]])
    uid = item["uid"]
    body = {"title": "Synthetic call 2", "day": today.isoformat(), "start": "10:00", "end": "10:30", "weekly": True}
    assert send("put", f"/{uid}", body).json()["saved"] is True
    following = client.get("/api/v1/calendar", {"w": 1}).json()
    assert following["offset"] == 1 and following["now"] is None  # the line of the current time: this week only
    [again] = [i for d in following["days"] for i in d["items"]]
    assert again["title"] == "Synthetic call 2" and again["weekly"] and "wöchentlich" in again["meta"]
    assert again["entry_day"] == today.isoformat()  # the routine's first day, not the day it is shown on
    # dragged: the same length at the new place; not beyond midnight
    tomorrow = (today + timedelta(days=1)).isoformat()
    send("post", f"/{uid}/move", {"from_day": today.isoformat(), "day": tomorrow, "start": "14:15"})
    late = send("post", f"/{uid}/move", {"from_day": tomorrow, "day": tomorrow, "start": "23:45"}).json()
    assert late["saved"] is False
    assert send("post", f"/{uid}/move", {"from_day": "x", "day": tomorrow, "start": "10:00"}).status_code == 404
    with subject_context(alice.subject_id):
        entry = PlanEntry.objects.get()
    assert (entry.day.isoformat(), entry.start.strftime("%H:%M"), entry.end.strftime("%H:%M")) == (
        tomorrow,
        "14:15",
        "14:45",
    )
    # nobody else's entry; no unknown action
    make_user("bob@example.com")
    bob = signed_in("bob@example.com")
    assert send("post", f"/{uid}/delete", who=bob).status_code == 404
    assert send("put", f"/{uid}", body, who=bob).status_code == 404
    assert [i for d in bob.get("/api/v1/calendar").json()["days"] for i in d["items"]] == []
    assert send("post", f"/{uid}/explode").status_code == 422
    assert send("post", f"/{uid}/delete").json()["saved"] is True
    with subject_context(alice.subject_id):
        assert not PlanEntry.objects.exists()
