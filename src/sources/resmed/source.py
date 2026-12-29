"""
ResMed CPAP devices (AirSense 10/11, AirCurve), imported from a ZIP of the
device's SD card. Findings: docs/quellen/resmed.md.

Card layout (AirSense 11):

* ``Identification.json`` (AirSense 11) or ``Identification.tgt`` (AirSense
  10): the device; its serial number is the account id.
* ``SETTINGS/CurrentSettings.json``: the current settings, with the time they
  were applied (UTC).
* ``STR.edf``: one data record per therapy day (noon to noon), ~80 values:
  usage, mask on/off times, pressure, leak, AHI and the settings of that day.
* ``DATALOG/<therapy day>/<YYYYMMDD_HHMMSS>_<kind>.edf`` per session:
  EVE (events: apnoeas, hypopnoeas, arousals) and CSL (Cheyne-Stokes
  respiration) share one time stamp per session; BRP (flow and pressure,
  25 Hz), PLD (pressure, leak, breathing rate ... every 2 s) and SA2 (pulse,
  SpO2) share one time stamp per mask-on period.

Records (data types):

* ``daily``: one per therapy day from STR.edf, all values physical, invalid
  ones null.
* ``sessions``: one per session: events and Cheyne-Stokes periods.
* ``recordings``: one per mask-on period: start, duration and the signals of
  BRP/PLD/SA2. The values themselves are only in the original files
  (RawFile): far too many for records (25 per second).
* ``settings``: the settings as applied at a point in time; each changed
  setting state becomes a new record, so the history builds up over uploads.
* ``device``: the identification file.

All original files of the format are kept encrypted (RawFile). Times on the
card are the device's local time; the user names the device's time zone on
upload (the card only has the current UTC offset).

Any part of the card can be uploaded: the whole card, some day folders (with
or without DATALOG/ around them), or single files without ZIP
(CurrentSettings.json, STR.edf, Identification.json). Every member is mapped
to its fixed path on the card (``CANONICAL``), so duplicates are recognised
however it was zipped. The device serial is in Identification and in every
EDF header ("SRN=…"); all must agree.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from .. import edf
from ..adapters import Capabilities, DataType, FileImport, FileSource, InvalidResponse, Record

SESSION_FILE = re.compile(r"^DATALOG/(\d{8})/(\d{8}_\d{6})_([A-Z0-9]{3})\.edf$")
# Where a member belongs on the card, whatever was zipped: the whole card,
# its folder, only some day folders (with or without DATALOG/), or single
# files. Each rule maps a member path to its canonical path on the card.
CANONICAL = [
    (re.compile(r"(?:^|/)(DATALOG/\d{8}/\d{8}_\d{6}_[A-Z0-9]{3}\.(?:edf|crc))$"), r"\1"),
    (re.compile(r"(?:^|/)(\d{8})/(\d{8}_\d{6}_[A-Z0-9]{3}\.(?:edf|crc))$"), r"DATALOG/\1/\2"),
    (re.compile(r"(?:^|/)(SETTINGS/[^/]+\.(?:json|tgt|crc))$"), r"\1"),
    (re.compile(r"(?:^|/)(CurrentSettings\.(?:json|crc))$"), r"SETTINGS/\1"),
    (re.compile(r"(?:^|/)(Identification\.(?:json|tgt|crc)|STR\.(?:edf|crc))$"), r"\1"),
]
SESSION_KINDS = {"EVE", "CSL"}
# The signals of a night minute by minute (ADR-0161): name, label prefixes in PLD/SA2, plausible range (else empty).
MINUTE_SIGNALS = (
    ("leak", ("Leak",), 0, 3),
    ("pressure", ("MaskPress", "Press"), 0, 40),
    ("resp_rate", ("RespRate",), 1, 60),
    ("spo2", ("SpO2",), 50, 100),
    ("pulse", ("Pulse",), 20, 250),
)


def _per_minute(f, index: int, low: float, high: float) -> list:
    """The median of each minute of one signal; minutes without a plausible value stay empty (None)."""
    from statistics import median

    h = f.header
    rate = h.signals[index].samples / h.record_duration if h.record_duration > 0 else 0
    if rate <= 0:
        return []
    minutes: dict[int, list] = {}
    for record in range(h.records):
        for n, value in enumerate(f.physical(record, index)):
            if value is None or not low <= value <= high:
                continue
            second = record * h.record_duration + n / rate
            minutes.setdefault(int(second // 60), []).append(value)
    count = int(h.duration // 60) + (1 if h.duration % 60 else 0)
    return [round(median(minutes[m]), 2) if m in minutes else None for m in range(count)]


RECORDING_KINDS = {"BRP", "PLD", "SA2", "SAD"}
# Annotations that only mark the start of the file.
NOT_EVENTS = {"Recording starts"}


def _manual() -> Capabilities:
    return Capabilities(manual_import=True)


MAX_STR_DAYS = 20_000


class ResMedSource(FileSource):
    needs = ("cpap",)  # "+ Enter" (ADR-0166)
    icon = "bed-double"
    source = "resmed"
    label = "ResMed (AirSense, AirCurve)"
    short_label = "ResMed"
    summary = _("CPAP device: the therapy nights from the SD card")
    version = "1"
    upload_help = _(
        "Take the SD card out of the device (only when it is switched off or the display says so) and "
        "upload a ZIP file with its content. It does not have to be the whole card: day folders from "
        "DATALOG are enough for new nights, and CurrentSettings.json (from SETTINGS) or STR.edf can also "
        "be uploaded on their own, without ZIP. Files %(brand)s already knows are not stored twice."
    )
    upload_steps = (
        _("Switch the device off and take out the SD card (on the side of the device)."),
        _(
            "On a computer: put the card into the card slot or a card reader. On an iPad: use an SD card adapter "
            "for the charging socket."
        ),
        _(
            "Computer: select all files on the card and choose “Compress” or “Send to → ZIP folder”. iPad: open the "
            "“Files” app, press and hold the card and choose “Compress”."
        ),
        _("Upload the ZIP file below. Then put the card back into the device."),
    )
    # ADR-0160: the card's folder instead of a ZIP; the first upload is often a gigabyte, mostly the recordings
    folder_upload = True
    size_hint = _(
        "The first upload of a whole card can be a gigabyte or more. Later the new day folders from DATALOG are enough."
    )
    skippable = (
        _(
            "Leave out the breathing flow curve (25 values a second): the largest part of the card. Usage, AHI, "
            "the events, leak, pressure and blood oxygen of each night stay."
        ),
        r"(^|/)DATALOG/.*_BRP\.edf$",
    )
    data_types = {
        t.name: t
        for t in (
            DataType(
                "daily",
                _("Daily summaries"),
                _manual(),
                domains=("sleep", "breathing"),
                description=_("Each therapy night: usage, AHI and its parts, leak, pressure and the mask-on times."),
            ),
            DataType(
                "sessions",
                _("Sessions and events"),
                _manual(),
                domains=("sleep", "breathing"),
                description=_("The single mask sessions and the breathing events of a night (apneas, hypopneas)."),
            ),
            DataType(
                "night",
                _("Course of the night"),
                _manual(),
                domains=("sleep", "breathing"),
                description=_(
                    "Each night minute by minute: leak, pressure, breathing rate and, with a finger sensor, "
                    "blood oxygen and pulse; the breathing events with their time."
                ),
            ),
            DataType(
                "recordings",
                _("Recordings (flow, pressure, leak, SpO2)"),
                _manual(),
                domains=("sleep", "breathing"),
                description=_(
                    "The detailed curves of the night: breathing flow, pressure, leak and, with a sensor, "
                    "blood oxygen. Large files."
                ),
            ),
            DataType(
                "settings",
                _("Device settings"),
                _manual(),
                domains=("breathing",),
                description=_("The therapy settings of the device, e.g. the pressure range."),
            ),
            DataType(
                "device",
                _("Device"),
                _manual(),
                domains=("breathing",),
                description=_("Model and software version of the device."),
            ),
        )
    }

    def data_type_of_file(self, path: str) -> str | None:
        name = path.rsplit("/", 1)[-1]
        if path.startswith("DATALOG/"):
            kind = name.rsplit(".", 1)[0][-3:]
            return "recordings" if kind in RECORDING_KINDS else "sessions" if kind in SESSION_KINDS else None
        if name.startswith("STR."):
            return "daily"
        if path.startswith("SETTINGS/"):
            return "settings"
        if name.startswith("Identification."):
            return "device"
        return None

    def import_archive(self, archive, device_tz: str) -> FileImport:
        """
        Any part of a card is accepted. The device is recognised by
        Identification.json/.tgt and by the serial number in the header of
        every EDF file; all of them must agree. Settings alone name no device:
        then ``account_id`` stays empty and the connection's device is assumed.
        """
        tz = ZoneInfo(device_tz)
        members, result = {}, FileImport(account_id="")
        for member in archive.paths:
            name = member.rsplit("/", 1)[-1]
            if name.startswith(".") or name == "Thumbs.db" or "__MACOSX/" in member:
                continue  # operating system leftovers, not counted
            for pattern, target in CANONICAL:
                match = pattern.search(member)
                if match:
                    path = match.expand(target)
                    if path in members:
                        raise InvalidResponse(gettext_noop("the archive contains the same file more than once"))
                    members[path] = member
                    break
            else:
                result.ignored += 1
        if not members:
            raise InvalidResponse(gettext_noop("this does not look like a ResMed SD card"))
        result.files = dict(members)

        serials = set()
        if "Identification.json" in members or "Identification.tgt" in members:
            device = self._device(archive, members)
            serials.add(device["serial"])
            result.device_label = device["label"]
            result.records["device"] = [Record(key="identification", payload=device["payload"])]
        if "SETTINGS/CurrentSettings.json" in members:
            result.records["settings"] = [self._settings(archive.read(members["SETTINGS/CurrentSettings.json"]))]
        if "STR.edf" in members:
            result.records["daily"] = self._daily(archive.read(members["STR.edf"]), tz, serials)
        result.records["sessions"], result.records["recordings"] = self._sessions(archive, members, tz, serials)
        result.records["night"] = self._nights(archive, members, tz, serials)
        if len(serials) > 1:
            raise InvalidResponse(gettext_noop("the files come from more than one device"))
        result.account_id = serials.pop() if serials else ""
        return result

    def single_file(self, head: bytes) -> str | None:
        """A file uploaded on its own, without ZIP: where it belongs on the card."""
        try:
            data = json.loads(head)
        except ValueError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("FlowGenerator"), dict):
            if "SettingProfiles" in data["FlowGenerator"]:
                return "SETTINGS/CurrentSettings.json"
            if "IdentificationProfiles" in data["FlowGenerator"]:
                return "Identification.json"
        try:
            header = edf.read_header(head)
        except edf.EdfError:
            return None
        labels = {s.label for s in header.signals}
        return "STR.edf" if {"Date", "MaskOn", "Duration"} <= labels else None

    # -- layout --

    @staticmethod
    def _serial(header: edf.Header, serials: set) -> None:
        """ResMed writes the device serial into every EDF header ("SRN=…")."""
        for token in header.recording.split():
            if token.startswith("SRN=") and len(token) > 4:
                serials.add(token[4:])

    @staticmethod
    def _device(archive, members: dict) -> dict:
        if "Identification.json" in members:
            try:
                data = json.loads(archive.read(members["Identification.json"]))
                product = data["FlowGenerator"]["IdentificationProfiles"]["Product"]
                serial = product["SerialNumber"]
            except (ValueError, KeyError, TypeError):
                raise InvalidResponse(gettext_noop("the device identification could not be read")) from None
            payload = data
        elif "Identification.tgt" in members:
            # AirSense 10: lines like "#SRN 23161234567".
            payload = {}
            for line in archive.read(members["Identification.tgt"]).decode("latin-1").splitlines():
                key, _, value = line.strip().partition(" ")
                if key.startswith("#") and len(key) > 1:
                    payload[key[1:]] = value.strip()
            serial = payload.get("SRN")
        else:
            raise InvalidResponse(gettext_noop("the device identification is missing"))
        if not isinstance(serial, str) or not serial.strip():
            raise InvalidResponse(gettext_noop("the device identification could not be read"))
        if not isinstance(payload, dict):
            raise InvalidResponse(gettext_noop("the device identification could not be read"))
        if "FlowGenerator" in payload:
            label = payload["FlowGenerator"]["IdentificationProfiles"]["Product"].get("ProductName", "")
        else:
            label = payload.get("PNA", "").replace("_", " ")
        return {"serial": serial.strip(), "payload": payload, "label": label if isinstance(label, str) else ""}

    @staticmethod
    def _settings(raw: bytes) -> Record:
        try:
            data = json.loads(raw)
            applied = data["FlowGenerator"]["SettingProfiles"]["Attributes"]["AppliedDateTime"]
        except (ValueError, KeyError, TypeError):
            raise InvalidResponse(gettext_noop("the device settings could not be read")) from None
        if not isinstance(data, dict) or not isinstance(applied, str):
            raise InvalidResponse(gettext_noop("the device settings could not be read"))
        try:
            moment = datetime.fromisoformat(applied.replace("Z", "+00:00"))
        except ValueError:
            moment = None
        if moment is not None and moment.tzinfo is None:
            moment = None
        return Record(key=applied[:200], payload=data, occurred_at=moment.astimezone(UTC) if moment else None)

    # -- daily summaries --

    def _daily(self, raw: bytes, tz: ZoneInfo, serials: set) -> list[Record]:
        try:
            f = edf.EdfFile(raw)
        except edf.EdfError:
            raise InvalidResponse(gettext_noop("STR.edf could not be read")) from None
        header = f.header
        # one record per therapy day: more than 20,000 (55 years) or none with a "Date" is no ResMed file (U-1)
        if header.records > MAX_STR_DAYS or "Date" not in {s.label for s in header.signals}:
            raise InvalidResponse(gettext_noop("STR.edf could not be read"))
        self._serial(header, serials)
        signals = [(i, s) for i, s in enumerate(header.signals) if s.label not in ("Crc16", edf.ANNOTATIONS)]
        units = {s.label: s.unit for _, s in signals}
        records = []
        for r in range(header.records):
            values = {}
            for i, s in signals:
                samples = f.physical(r, i)
                values[s.label] = samples[0] if s.samples == 1 else samples
            if all(v is None or (isinstance(v, list) and all(x is None for x in v)) for v in values.values()):
                continue
            start_local = header.start + timedelta(days=r)
            day = start_local.date()
            stated = values.get("Date")
            if isinstance(stated, (int, float)) and date(1970, 1, 1) + timedelta(days=int(stated)) != day:
                raise InvalidResponse(gettext_noop("STR.edf contains inconsistent dates"))
            records.append(
                Record(
                    key=day.isoformat(),
                    payload={
                        "therapy_day": day.isoformat(),
                        "day_starts": start_local.isoformat(),
                        "values": values,
                        "units": units,
                    },
                    occurred_at=start_local.replace(tzinfo=tz).astimezone(UTC),
                    occurred_tz=tz.key,
                )
            )
        return records

    # -- sessions and recordings --

    def _sessions(self, archive, members: dict, tz: ZoneInfo, serials: set) -> tuple[list[Record], list[Record]]:
        groups: dict[str, dict[str, tuple[str, str]]] = {}
        for path, member in members.items():
            m = SESSION_FILE.match(path)
            if m:
                therapy_day, stamp, kind = m.groups()
                groups.setdefault(stamp, {})[kind] = (path, member, therapy_day)
        sessions, recordings = [], []
        for stamp, files in sorted(groups.items()):
            start = datetime.strptime(stamp, "%Y%m%d_%H%M%S")
            therapy_day = next(iter(files.values()))[2]
            occurred = dict(occurred_at=start.replace(tzinfo=tz).astimezone(UTC), occurred_tz=tz.key)
            base = {
                "start": start.isoformat(),
                "therapy_day": f"{therapy_day[:4]}-{therapy_day[4:6]}-{therapy_day[6:]}",
            }
            if files.keys() & SESSION_KINDS:
                payload = dict(base, files=sorted(p for p, _, _ in files.values()))
                for kind, field in (("EVE", "events"), ("CSL", "csr")):
                    if kind in files:
                        payload[field] = self._annotations(archive.read(files[kind][1]), serials)
                sessions.append(Record(key=stamp, payload=payload, **occurred))
            if files.keys() & RECORDING_KINDS:
                payload = dict(base, files={}, duration_s=0.0)
                for kind in sorted(files.keys() & RECORDING_KINDS):
                    path, member, _ = files[kind]
                    header = self._header(archive, member)
                    self._serial(header, serials)
                    payload["files"][kind] = {
                        "path": path,
                        "duration_s": header.duration,
                        "signals": [
                            {"label": s.label, "unit": s.unit, "rate_hz": s.rate_hz(header.record_duration)}
                            for s in header.signals
                            if s.label != "Crc16"
                        ],
                    }
                    payload["duration_s"] = max(payload["duration_s"], header.duration)
                recordings.append(Record(key=stamp, payload=payload, **occurred))
        return sessions, recordings

    # -- the course of each night (ADR-0161) --

    def _nights(self, archive, members: dict, tz: ZoneInfo, serials: set) -> list[Record]:
        """One record per therapy day: the mask-on periods minute by minute (leak, pressure, breathing rate from PLD;
        blood oxygen and pulse from SA2) and the events with their local time (EVE, CSL). The flow curve (BRP) is not
        needed: 25 values a second, for a minute's view far too fine."""
        days: dict[str, dict] = {}
        for path, member in sorted(members.items()):
            m = SESSION_FILE.match(path)
            if not m or m.group(3) not in ("PLD", "SA2", "SAD", "EVE", "CSL"):
                continue
            therapy_day, stamp, kind = m.groups()
            start = datetime.strptime(stamp, "%Y%m%d_%H%M%S")
            night = days.setdefault(therapy_day, {"periods": {}, "events": [], "csr_minutes": 0.0})
            if kind in ("EVE", "CSL"):
                for event in self._annotations(archive.read(member), serials):
                    at = start + timedelta(seconds=event["onset_s"])
                    if kind == "EVE":
                        night["events"].append(
                            {
                                "at": at.isoformat(timespec="seconds"),
                                "type": event["type"],
                                "duration_s": event["duration_s"],
                            }
                        )
                    elif event["duration_s"]:
                        night["csr_minutes"] += event["duration_s"] / 60
                continue
            try:
                f = edf.EdfFile(archive.read(member))
            except edf.EdfError:
                raise InvalidResponse(gettext_noop("a recording file could not be read")) from None
            self._serial(f.header, serials)
            period = night["periods"].setdefault(stamp, {"start": start.isoformat(timespec="seconds"), "minutes": 0})
            for name, prefixes, low, high in MINUTE_SIGNALS:
                index = next(
                    (i for i, sig in enumerate(f.header.signals) if any(sig.label.startswith(p) for p in prefixes)),
                    None,
                )
                if index is None:
                    continue
                per_minute = _per_minute(f, index, low, high)
                if any(v is not None for v in per_minute):
                    period[name] = per_minute
                    period["minutes"] = max(period["minutes"], len(per_minute))
        records = []
        for therapy_day, night in sorted(days.items()):
            day = f"{therapy_day[:4]}-{therapy_day[4:6]}-{therapy_day[6:]}"
            periods = [p for _stamp, p in sorted(night["periods"].items()) if p["minutes"]]
            if not periods and not night["events"]:
                continue
            records.append(
                Record(
                    key=day,
                    payload={
                        "therapy_day": day,
                        "tz": tz.key,
                        "periods": periods,
                        "events": sorted(night["events"], key=lambda e: e["at"]),
                        "events_recorded": any(
                            p.endswith("_EVE.edf") and p.startswith(f"DATALOG/{therapy_day}/") for p in members
                        ),
                        "csr_minutes": round(night["csr_minutes"], 1),
                    },
                )
            )
        return records

    @staticmethod
    def _header(archive, member: str) -> edf.Header:
        head = archive.read(member, limit=256)
        try:
            count = int(head[252:256].decode("ascii").strip())
            return edf.read_header(archive.read(member, limit=256 * (count + 1)))
        except (ValueError, UnicodeDecodeError, edf.EdfError):
            raise InvalidResponse(gettext_noop("a recording file could not be read")) from None

    def _annotations(self, raw: bytes, serials: set) -> list[dict]:
        try:
            f = edf.EdfFile(raw)
            self._serial(f.header, serials)
            found = f.annotations()
        except edf.EdfError:
            raise InvalidResponse(gettext_noop("an event file could not be read")) from None
        return [
            {"onset_s": onset, "duration_s": duration, "type": text}
            for onset, duration, text in found
            if text not in NOT_EVENTS
        ]
