"""
"+ Enter" (ADR-0166): fixed groups, uploads only where they fit, "Recent" from the own entries, today's status.
Synthetic people and entries only.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.conf import settings
from django.db import connections
from django.urls import reverse
from django.utils import timezone

from test_analysis import client_for

BERLIN = ZoneInfo("Europe/Berlin")
NOON = datetime(2026, 12, 10, 12, 0, tzinfo=BERLIN)
ALL = [
    "diary", "pain", "stress", "illness", "questionnaires", "bloodpressure", "lab", "meds", "sleepcare", "cycle",
    "menopause", "men",
]  # fmt: skip


def _own(subject_id, data_type: str, at: datetime, payload: dict | None = None) -> None:
    from health.manual import ACCOUNT, SOURCE
    from sources.models import RawRecord

    payload = payload or {"day": at.date().isoformat()}
    RawRecord.objects.create(
        subject_id=subject_id,
        source=SOURCE,
        external_account_id=ACCOUNT,
        data_type=data_type,
        source_key=str(uuid.uuid4()),
        payload=payload,
        payload_sha256="x",
        occurred_at=at,
        first_seen_at=at,
        last_seen_at=at,
    )


def _hub(user, now=NOON) -> dict:
    from core.rls import subject_context
    from home import hubs

    with timezone.override(BERLIN), subject_context(user.subject_id):
        return hubs.entry_hub(user, now)


def _imported():
    """Imported inside the tests: importing the app's modules while pytest collects loads the translations early and
    changes what other tests see (tests/test_legal_wording.py)."""
    from core.rls import subject_context
    from home import hubs, usage

    return subject_context, hubs, usage


def _tiles(hub) -> list[dict]:
    return [t for g in hub["groups"] for t in g["tiles"]]


@pytest.mark.django_db
def test_the_groups_keep_their_order_and_leave_out_the_empty_ones(make_user):
    subject_context, hubs, usage = _imported()
    user = make_user("ada@example.com", modules=ALL)
    hub = _hub(user)
    assert hub["grouped"]
    assert [g["key"] for g in hub["groups"]] == ["feel", "measure", "care", "phase", "file"]  # no source switched on
    feel = next(g for g in hub["groups"] if g["key"] == "feel")
    assert [t["key"] for t in feel["tiles"]] == ["diary", "pain", "stress", "illness", "questionnaire"]
    assert [t["key"] for t in _tiles(hub)].count("blood_pressure") == 1  # the measuring page only (ADR-0068)
    few = _hub(make_user("bo@example.com", modules=["diary"]))
    assert not few["grouped"] and len(_tiles(few)) <= 8
    assert "phase" not in [g["key"] for g in few["groups"]]


@pytest.mark.django_db
def test_uploads_show_only_when_switched_on(make_user):
    """request, 2026-12-12: the Apple Health tile stood under "+ Enter" though it was never switched on. 2026-12-13: after
    a ResMed import its tile was missing, because "cpap" was off: switched on is enough."""
    subject_context, hubs, usage = _imported()
    from sources.models import SourceConnection

    def switch_on(user, *sources):
        with subject_context(user.subject_id):
            for source in sources:
                SourceConnection.objects.create(subject_id=user.subject_id, source=source, status="active")

    plain = make_user("cy@example.com", modules=["diary"])
    assert [t["key"] for t in _tiles(_hub(plain)) if t["key"].startswith("upload:")] == []  # nothing switched on
    switch_on(plain, "apple_health", "resmed")
    assert sorted(t["key"] for t in _tiles(_hub(plain)) if t["key"].startswith("upload:")) == [
        "upload:apple_health",
        "upload:resmed",
    ]
    both = make_user("di@example.com", modules=["diary", "cpap", "glucose"])
    switch_on(both, "apple_health", "resmed", "libreview")
    keys = {t["key"] for t in _tiles(_hub(both))}
    assert {"upload:resmed", "upload:apple_health"} <= keys
    assert ("upload:libreview" in keys) == settings.KINDLY_GLUCOSE  # installed with the glucose functions only
    resmed = next(t for t in _tiles(_hub(both)) if t["key"] == "upload:resmed")
    assert resmed["href"] == reverse("sources:upload", args=["resmed"]) and resmed["icon"] == "bed-double"


@pytest.mark.django_db
def test_recent_comes_from_two_used_tiles_on_at_most_four_and_they_stay_in_their_group(make_user):
    subject_context, hubs, usage = _imported()
    user = make_user("ed@example.com", modules=ALL)
    with subject_context(user.subject_id):
        _own(user.subject_id, "mind_general", NOON - timedelta(days=1))
    assert _hub(user)["recent"] == []  # one used tile: no row
    with subject_context(user.subject_id):
        for days in range(3):
            _own(user.subject_id, "entry_vitals", NOON - timedelta(days=days), {"values": {usage.SYSTOLIC: 120}})
        for days, kind in enumerate(["sleep_diary", "men_day", "illness_day", "measurement"]):
            _own(user.subject_id, kind, NOON - timedelta(days=days + 1))
        _own(user.subject_id, "mind_stress", NOON - timedelta(days=20))  # older than 14 days
    hub = _hub(user)
    recent = [t["key"] for t in hub["recent"]]
    assert recent[0] == "blood_pressure" and len(recent) == 4 and "stress" not in recent
    assert "blood_pressure" in [t["key"] for t in next(g for g in hub["groups"] if g["key"] == "measure")["tiles"]]


@pytest.mark.django_db
def test_today_counts_only_what_was_noted_today_in_the_persons_zone(make_user):
    subject_context, hubs, usage = _imported()
    user = make_user("fa@example.com", modules=ALL)
    with subject_context(user.subject_id):
        _own(user.subject_id, "sleep_diary", datetime(2026, 12, 9, 23, 30, tzinfo=BERLIN))  # the evening before
        _own(
            user.subject_id,
            "entry_vitals",
            datetime(2026, 12, 10, 7, 40, tzinfo=BERLIN),
            {"values": {usage.SYSTOLIC: 118}},
        )
        _own(user.subject_id, "women_day", datetime(2026, 12, 10, 8, 5, tzinfo=BERLIN), {"hot_flushes": 3})
    tiles = {t["key"]: t for t in _tiles(_hub(user))}
    assert tiles["blood_pressure"]["today"] == "07:40"
    assert tiles["sleep_diary"]["today"] is None
    assert tiles["menopause"]["today"] == "08:05" and tiles["cycle"]["today"] is None
    assert tiles["value"]["today"] is None and tiles["lab"]["today"] is None  # not daily: no status


@pytest.mark.django_db
def test_medications_show_how_many_of_today_are_ticked_off(make_user):
    subject_context, hubs, usage = _imported()
    from meds.models import TAKEN
    from meds.service import record, save

    user = make_user("gu@example.com", modules=ALL)
    with subject_context(user.subject_id):
        med = save(
            user.subject_id,
            None,
            {"name": "Synthetol", "form": "tablet", "as_needed": False, "times": ["08:00", "20:00"]},
        )
        record(med, TAKEN, timezone.localdate(), "08:00")
        with timezone.override(BERLIN):
            meds = usage.entry_usage(user.subject_id)["meds"]
    assert (meds["done"], meds["due"]) == (1, 2) and meds["count"] == 1


@pytest.mark.django_db
def test_the_usage_takes_a_fixed_number_of_queries(make_user, django_assert_num_queries):
    """One over the own entries, one over the medications taken, two for today's plan (ADR-0166, AP4)."""
    subject_context, hubs, usage = _imported()
    user = make_user("hu@example.com", modules=ALL)
    from meds.service import save

    with subject_context(user.subject_id):
        save(user.subject_id, None, {"name": "Synthetol", "form": "tablet", "as_needed": False, "times": ["08:00"]})
        for days in range(10):
            _own(user.subject_id, "mind_general", NOON - timedelta(days=days))
            _own(user.subject_id, "entry_vitals", NOON - timedelta(days=days), {"values": {usage.SYSTOLIC: 120}})
        with timezone.override(BERLIN), django_assert_num_queries(4, connection=connections["data"]):
            usage.entry_usage(user.subject_id, NOON)


def test_no_icon_twice_over_every_tile():
    subject_context, hubs, usage = _imported()
    from sources import registry
    from sources.adapters import FileSource

    icons = {e.key: e.icon for e in hubs.ENTRIES}  # the two tiles for blood pressure: one key, one icon
    icons.update({f"upload:{a.source}": a.icon for a in registry.all_adapters() if isinstance(a, FileSource)})
    assert len(set(icons.values())) == len(icons), icons
    assert len({e.key: e.icon for e in hubs.ENTRIES if e.key == "blood_pressure"}) == 1


@pytest.mark.django_db
def test_the_api_gives_the_groups_recent_and_status(make_user):
    subject_context, hubs, usage = _imported()
    make_user("iv@example.com", modules=["diary", "meds"])
    client = client_for("iv@example.com")
    hub = client.get("/api/v1/home/entry").json()
    assert set(hub) == {"grouped", "groups", "recent", "modules"}
    hrefs = [t["href"] for g in hub["groups"] for t in g["tiles"]]
    assert reverse("mind:diary") in hrefs and reverse("meds:index") + "#today" in hrefs
    assert reverse("women:index") + "#day" not in hrefs


@pytest.mark.django_db
def test_a_source_of_files_is_switched_on_and_off_on_the_page_of_the_sources(make_user):
    """request, 2026-12-13: "erstelle einmal einen Aktivieren/Deaktivieren-Button bei den Datenquellen"."""
    from test_sharing import signed_in

    subject_context, hubs, usage = _imported()
    from sources.models import SourceConnection

    user = make_user("ed@example.com", modules=["diary"])
    client = signed_in("ed@example.com")

    def card(source):
        found = client.get("/api/v1/sources").json()
        return next(c for c in found["connected"] + found["available"] if c["source"] == source)

    def switch(on):
        return client.put("/api/v1/sources/resmed/switch", {"on": on}, content_type="application/json")

    assert card("resmed")["switch"] == "off" and card("garmin")["switch"] is None
    assert switch(True).json()["saved"] is True
    assert card("resmed")["switch"] == "on"
    assert "upload:resmed" in {t["key"] for t in _tiles(_hub(user))}
    switch(False)
    assert card("resmed")["switch"] == "off" and "nicht unter" in card("resmed")["lines"][0]
    assert "upload:resmed" not in {t["key"] for t in _tiles(_hub(user))}
    with subject_context(user.subject_id):
        assert SourceConnection.objects.filter(source="resmed").exists()  # the connection and its data stay
    assert client.put("/api/v1/sources/garmin/switch", {"on": True}, content_type="application/json").status_code == 404
