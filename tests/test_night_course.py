"""
The course of a night (ADR-0161): the card's events, leak, pressure and blood oxygen minute by minute become a
record per night and values for the analyses; the page shows them on one axis with the watch. Synthetic data.
"""

import io
from datetime import datetime, timedelta

import pytest
from django.utils import timezone

from conftest import db_role, login
from core.rls import subject_context
from sources.files import Archive
from sources.resmed.mappers import resmed_night
from sources.resmed.source import ResMedSource
from synthetic_resmed import SERIAL, annotations_file, crc, sd_card, write_edf, zip_bytes

PLD = [
    {"label": "MaskPress.2s", "unit": "cmH2O", "phys": (0, 50), "dig": (0, 2500), "samples": 30},
    {"label": "Leak.2s", "unit": "L/s", "phys": (0, 2), "dig": (0, 100), "samples": 30},
    {"label": "RespRate.2s", "unit": "bpm", "phys": (0, 60), "dig": (0, 60), "samples": 30},
]
SA2 = [
    {"label": "Pulse.1s", "unit": "bpm", "phys": (0, 300), "dig": (0, 300), "samples": 60},
    {"label": "SpO2.1s", "unit": "%", "phys": (0, 100), "dig": (0, 100), "samples": 60},
]
START = datetime(2026, 11, 1, 22, 30, 0)


def _card():
    minutes = 10
    # pressure 10 cmH2O (500), leak 0.1 L/s (5) and from minute 6 0.6 L/s (30), breathing 14/min
    pld = [[[500] * 30, [5 if m < 6 else 30] * 30, [14] * 30, [0]] for m in range(minutes)]
    sa2 = [[[62] * 60, [95 if m != 3 else 89] * 60, [0]] for m in range(minutes)]
    card = sd_card(days=1)
    folder = f"DATALOG/{START:%Y%m%d}"
    for path in [p for p in card if p.startswith(folder)]:
        del card[path]
    stamp = f"{START:%Y%m%d_%H%M%S}"
    card[f"{folder}/{stamp}_PLD.edf"] = write_edf(START, PLD + [crc()], pld, record_duration=60, serial=SERIAL)
    card[f"{folder}/{stamp}_SA2.edf"] = write_edf(START, SA2 + [crc()], sa2, record_duration=60, serial=SERIAL)
    card[f"{folder}/{stamp}_EVE.edf"] = annotations_file(
        START, [(120, 12, "Obstructive Apnea"), (300, 10, "Hypopnea"), (420, 11, "Central Apnea")]
    )
    return card


def test_the_night_becomes_a_record_minute_by_minute():
    result = ResMedSource().import_archive(Archive(io.BytesIO(zip_bytes(_card()))), "Europe/Berlin")
    [night] = result.records["night"]
    payload = night.payload
    assert night.key == "2026-11-01" and payload["tz"] == "Europe/Berlin" and payload["events_recorded"]
    [period] = payload["periods"]
    assert period["minutes"] == 10 and period["pressure"][0] == 10.0 and period["leak"][7] == 0.6
    assert period["spo2"][3] == 89.0 and period["pulse"][0] == 62.0 and period["resp_rate"][0] == 14.0
    assert [e["at"] for e in payload["events"]] == ["2026-11-01T22:32:00", "2026-11-01T22:35:00", "2026-11-01T22:37:00"]


@pytest.mark.django_db
def test_the_night_gives_values_for_the_analyses():
    result = ResMedSource().import_archive(Archive(io.BytesIO(zip_bytes(_card()))), "Europe/Berlin")
    [night] = result.records["night"]
    found = {o.concept: o.value for o in resmed_night(night.payload, None).observations}
    assert found["kindly:cpap.events_obstructive"] == 1 and found["kindly:cpap.events_central"] == 1
    assert found["kindly:cpap.events_hypopnea"] == 1 and found["kindly:cpap.events_unclassified"] == 0
    assert found["kindly:cpap.leak_large"] == 4 and found["kindly:cpap.pressure_median"] == 10.0
    assert found["kindly:cpap.spo2_min"] == 89.0 and found["kindly:cpap.pulse_avg"] == 62.0
    from analysis.data import feature_catalogue

    assert "obs:kindly:cpap.events_obstructive" in feature_catalogue()  # analysed like every other value


def test_the_folder_upload_leaves_out_only_the_flow_curve():
    import re

    pattern = re.compile(ResMedSource.skippable[1], re.IGNORECASE)
    assert pattern.search("SDCARD/DATALOG/20261101/20261101_223040_BRP.edf")
    for kind in ("PLD", "SA2", "EVE", "CSL"):
        assert not pattern.search(f"DATALOG/20261101/20261101_223040_{kind}.edf")


@pytest.mark.django_db
def test_the_api_gives_the_device_and_the_watch_as_numbers_in_the_persons_zone(make_user, client):
    from sources.models import RawRecord
    from sources.sync import payload_hash

    alice = make_user("alice@example.com")
    login(client, "alice@example.com")
    result = ResMedSource().import_archive(Archive(io.BytesIO(zip_bytes(_card()))), "Europe/Berlin")
    [night] = result.records["night"]
    start = timezone.make_aware(START) - timedelta(minutes=5)
    ms = int(start.timestamp() * 1000)
    sleep = {
        "calendarDate": "2026-11-02",
        "sleepTimeSeconds": 600,
        "sleepStartTimestampGMT": ms,
        "sleepEndTimestampGMT": ms + 20 * 60000,
        "deepSleepSeconds": 120,
    }
    pulse = {"calendarDate": "2026-11-01", "heartRateValues": [[ms + n * 120000, 60 + n] for n in range(10)]}
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        for source, kind, key, payload in (
            ("resmed", "night", "2026-11-01", night.payload),
            ("garmin", "sleep", "2026-11-02", sleep),
            ("garmin", "heart_rate", "2026-11-01", pulse),
        ):
            RawRecord.objects.create(
                subject_id=alice.subject_id,
                source=source,
                external_account_id="SYN",
                data_type=kind,
                source_key=key,
                payload=payload,
                payload_sha256=payload_hash(payload),
                first_seen_at=timezone.now(),
                last_seen_at=timezone.now(),
            )
    night = client.get("/api/v1/health/nights/2026-11-02").json()
    assert not night["empty"] and [s["key"] for s in night["spans"]] == ["sleep", "mask"]
    assert night["start"].endswith("+01:00") and night["start"][11:16] == "22:00"  # full hours, the person's zone
    assert [e["kind"] for e in night["events"]] == ["obstructive", "hypopnea", "central"] and night["events_recorded"]
    series = {(s["key"], s["source"]) for s in night["series"]}
    assert series >= {
        ("leak", "device"),
        ("pressure", "device"),
        ("spo2", "device"),
        ("pulse", "device"),
        ("pulse", "watch"),
    }
    leak = next(s for s in night["series"] if s["key"] == "leak")
    assert max(v for _t, v in leak["points"]) == 36.0  # 0.6 L/s as L/min, numbers, nothing formatted
    assert night["figures"] == {
        "mask_minutes": 10,
        "sleep_minutes": 20,
        "events": 3,
        "large_leak_minutes": 4,
        "lowest_spo2": 89.0,
    }
    assert night["phases"]["deep"] == 2
    assert client.get("/api/v1/health/nights/2026-10-01").json()["empty"]
    # another person never sees this night (Row-Level Security, as for every page)
    from django.test import Client

    make_user("bob@example.com")
    other = Client()
    login(other, "bob@example.com")
    assert other.get("/api/v1/health/nights/2026-11-02").json()["empty"]
