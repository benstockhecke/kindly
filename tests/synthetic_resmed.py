"""
Synthetic EDF files and a synthetic ResMed SD card for the tests.

The layout and the signal definitions follow the structure of an
AirSense 11 card (docs/quellen/resmed.md); every value is invented.
"""

from __future__ import annotations

import io
import json
import struct
import zipfile
from datetime import datetime, timedelta

SERIAL = "00000000001"


def _field(text, width: int) -> bytes:
    raw = str(text).encode("ascii")
    assert len(raw) <= width, (text, width)
    return raw.ljust(width, b" ")


def write_edf(
    start: datetime,
    signals: list[dict],
    records: list[list[list[int]]],
    *,
    record_duration: float,
    reserved: str = "",
    records_field: int | None = None,
    serial: str | None = None,
) -> bytes:
    """signals: dicts with label, unit, phys (min, max), dig (min, max), samples.
    records: per data record, per signal, the digital samples."""
    n = len(signals)
    head = b"".join(
        [
            _field("0", 8),
            _field("X X X X", 80),
            _field(
                f"Startdate {start.strftime('%d-%b-%Y').upper()}"
                + (f" X X X SRN={serial} MID=0 BID=0" if serial else " X X X"),
                80,
            ),
            _field(start.strftime("%d.%m.%y"), 8),
            _field(start.strftime("%H.%M.%S"), 8),
            _field(256 * (n + 1), 8),
            _field(reserved, 44),
            _field(len(records) if records_field is None else records_field, 8),
            _field(f"{record_duration:g}", 8),
            _field(n, 4),
        ]
    )
    columns = [
        ("label", 16),
        ("transducer", 80),
        ("unit", 8),
        ("phys_min", 8),
        ("phys_max", 8),
        ("dig_min", 8),
        ("dig_max", 8),
        ("prefilter", 80),
        ("samples", 8),
        ("reserved", 32),
    ]
    values = {
        "label": lambda s: s["label"],
        "transducer": lambda s: "",
        "unit": lambda s: s.get("unit", ""),
        "phys_min": lambda s: s["phys"][0],
        "phys_max": lambda s: s["phys"][1],
        "dig_min": lambda s: s["dig"][0],
        "dig_max": lambda s: s["dig"][1],
        "prefilter": lambda s: "",
        "samples": lambda s: s["samples"],
        "reserved": lambda s: "",
    }
    head += b"".join(_field(values[name](s), width) for name, width in columns for s in signals)
    body = b""
    for record in records:
        for signal, samples in zip(signals, record):
            if isinstance(samples, bytes):
                body += samples.ljust(2 * signal["samples"], b"\x00")
            else:
                assert len(samples) == signal["samples"]
                body += struct.pack(f"<{len(samples)}h", *samples)
    return head + body


def crc():
    return {"label": "Crc16", "phys": (-32768, 32767), "dig": (-32768, 32767), "samples": 1}


def tal(onset: float, text: str, duration: float | None = None) -> bytes:
    timing = f"+{onset:g}" + (f"\x15{duration:g}" if duration is not None else "")
    return f"{timing}\x14{text}\x14\x00".encode()


def annotations_file(start: datetime, events: list[tuple[float, float | None, str]], serial: str = SERIAL) -> bytes:
    sig = {"label": "EDF Annotations", "phys": (-32768, 32767), "dig": (-32768, 32767), "samples": 31}
    records = [[tal(0, "") + tal(0, "Recording starts"), [0]]]
    for onset, duration, text in events:
        records.append([tal(onset, "") + tal(onset, text, duration), [0]])
    return write_edf(start, [sig, crc()], records, record_duration=0, reserved="EDF+D", serial=serial)


STR_SIGNALS = [
    {"label": "Date", "phys": (0, 24836), "dig": (0, 24836), "samples": 1},
    {"label": "MaskOn", "unit": "MINUTES", "phys": (0, 1440), "dig": (0, 1440), "samples": 20},
    {"label": "MaskOff", "unit": "MINUTES", "phys": (0, 1440), "dig": (0, 1440), "samples": 20},
    {"label": "Duration", "unit": "min.", "phys": (0, 1440), "dig": (0, 1440), "samples": 1},
    {"label": "Leak.50", "unit": "L/s", "phys": (0, 2), "dig": (0, 100), "samples": 1},
    {"label": "AHI", "phys": (0, 240), "dig": (0, 2400), "samples": 1},
    {"label": "S.EPR.Level", "unit": "cmH2O", "phys": (1, 3), "dig": (50, 150), "samples": 1},
]


def str_file(first_day: datetime, days: int, *, unused_day: int | None = None, serial: str = SERIAL) -> bytes:
    records = []
    for n in range(days):
        day = (first_day + timedelta(days=n)).date()
        epoch = (day - datetime(1970, 1, 1).date()).days
        if n == unused_day:
            records.append([[-1], [-1] * 20, [-1] * 20, [-1], [-1], [-1], [-1], [0]])
            continue
        mask_on = [600 + n] + [-1] * 19
        mask_off = [1080 + n] + [-1] * 19
        records.append([[epoch], mask_on, mask_off, [480], [12 + n], [15 + n], [100], [0]])
    return write_edf(
        first_day.replace(hour=12, minute=0, second=0),
        STR_SIGNALS + [crc()],
        records,
        record_duration=86400,
        serial=serial,
    )


PLD_SIGNALS = [
    {"label": "Press.2s", "unit": "cmH2O", "phys": (0, 50), "dig": (0, 2500), "samples": 30},
    {"label": "Leak.2s", "unit": "L/s", "phys": (0, 2), "dig": (0, 100), "samples": 30},
]
BRP_SIGNALS = [
    {"label": "Flow.40ms", "unit": "L/s", "phys": (-2, 3), "dig": (-1000, 1500), "samples": 1500},
    {"label": "Press.40ms", "unit": "cmH2O", "phys": (0, 40), "dig": (0, 2000), "samples": 1500},
]
SA2_SIGNALS = [
    {"label": "Pulse.1s", "unit": "bpm", "phys": (0, 300), "dig": (0, 300), "samples": 60},
    {"label": "SpO2.1s", "unit": "%", "phys": (0, 100), "dig": (0, 100), "samples": 60},
]


def signal_file(start: datetime, signals: list[dict], minutes: int, serial: str = SERIAL) -> bytes:
    records = [[[s["dig"][0] + 1] * s["samples"] for s in signals] + [[0]] for _ in range(minutes)]
    return write_edf(start, signals + [crc()], records, record_duration=60, serial=serial)


IDENTIFICATION = {
    "FlowGenerator": {
        "IdentificationProfiles": {
            "Product": {"SerialNumber": SERIAL, "ProductName": "AirSense 11 AutoSet", "ProductCode": "39000"},
            "Software": {"ApplicationIdentifier": "SX000-0000"},
        }
    }
}

SETTINGS = {
    "FlowGenerator": {
        "SettingProfiles": {
            "Attributes": {
                "AppliedDateTime": "2026-07-27T20:08:00.000Z",
                "Source": "Device",
                "TransactionIdentifier": 7,
            },
            "FeatureProfiles": {
                "EprFeature": {"EprEnable": "On", "EprPressure": 2},
                "TimeZoneFeature": {"TimeZoneOffset": "+01:00"},
            },
        }
    }
}


def sd_card(
    *, prefix: str = "", serial: str = SERIAL, days: int = 3, extra: dict | None = None, settings: dict | None = None
) -> dict[str, bytes]:
    """Files of a synthetic card: path -> bytes."""
    first = datetime(2026, 11, 1, 12, 0, 0)
    ident = json.loads(json.dumps(IDENTIFICATION))
    ident["FlowGenerator"]["IdentificationProfiles"]["Product"]["SerialNumber"] = serial
    files = {
        "Identification.json": json.dumps(ident).encode(),
        "Identification.crc": b"\x00\x01\x02\x03",
        "SETTINGS/CurrentSettings.json": json.dumps(settings or SETTINGS).encode(),
        "SETTINGS/CurrentSettings.crc": b"\x00\x01\x02\x03",
        "STR.edf": str_file(first, days, serial=serial),
        ".DS_Store": b"finder junk",
    }
    for n in range(days):
        day = first + timedelta(days=n)
        folder = f"DATALOG/{day:%Y%m%d}"
        session = day.replace(hour=22, minute=30)
        files[f"{folder}/{session:%Y%m%d_%H%M%S}_EVE.edf"] = annotations_file(
            session,
            [
                (600, 10, "Obstructive Apnea"),
                (1800, 12, "Hypopnea"),
                (3600, None, "Arousal"),
            ],
            serial=serial,
        )
        files[f"{folder}/{session:%Y%m%d_%H%M%S}_CSL.edf"] = annotations_file(session, [], serial=serial)
        # Two mask-on periods; the second one starts after midnight.
        for start, minutes in ((session + timedelta(seconds=40), 3), (session + timedelta(hours=2), 2)):
            stamp = f"{start:%Y%m%d_%H%M%S}"
            files[f"{folder}/{stamp}_BRP.edf"] = signal_file(start, BRP_SIGNALS, minutes, serial=serial)
            files[f"{folder}/{stamp}_PLD.edf"] = signal_file(start, PLD_SIGNALS, minutes, serial=serial)
            files[f"{folder}/{stamp}_SA2.edf"] = signal_file(start, SA2_SIGNALS, minutes, serial=serial)
    files.update(extra or {})
    return {prefix + path: data for path, data in files.items()}


def zip_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, data in files.items():
            archive.writestr(path, data)
    return buffer.getvalue()
