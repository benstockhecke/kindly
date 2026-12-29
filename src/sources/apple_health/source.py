"""
Apple Health export (ADR-0159): the ZIP the Health app makes under "Profile → Export All Health Data", uploaded
through the file inbox (ADR-0011). Apple offers no interface over the internet (HealthKit lives on the iPhone);
the export is the way without an app of our own. Parsed in the worker, never in the web process.

``apple_health_export/export.xml`` often has gigabytes: it is read as a stream (expat, standard library), never
whole. Entity declarations are refused (no "billion laughs"), external entities are never loaded.

What is kept: one record per data type and day, with the day's sum, mean or last value of each value per source
of Apple Health (iPhone, Watch, other apps): those overlap (the iPhone and the Watch count the same steps), so the
mapper chooses, like the Health app, one source for a sum and does not add them up. A source appears only as a
short pseudonym (``s-`` and 8 hex digits of its name's hash): the names hold the person's name ("Bens Apple Watch").
The export itself is not kept: it is large and holds much that kindly does not read (ADR-0159).

Sleep counts for the day of waking up (as everywhere in kindly): a part of the night belongs to the day of its end
plus six hours, so 23:30 belongs to the next day, 07:00 and a nap at 15:00 to the same day.
"""

from __future__ import annotations

import hashlib
import posixpath
from collections import defaultdict
from datetime import datetime, timedelta
from xml.parsers import expat

from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from ..adapters import Capabilities, DataType, FileImport, FileSource, InvalidResponse, Record

ACCOUNT = "apple-health"
MAX_XML_BYTES = 12 * 1024**3
HK = "HKQuantityTypeIdentifier"

# Apple's type -> (data type, key, how a day sums up, unit converters {Apple unit: factor}, plausible range)
SUM, MEAN, LAST = "sum", "mean", "last"
KCAL = {"kcal": 1, "Cal": 1, "kJ": 1 / 4.184}
QUANTITIES = {
    f"{HK}StepCount": ("activity", "steps", SUM, {"count": 1}, (0, 200000)),
    f"{HK}ActiveEnergyBurned": ("activity", "active_kcal", SUM, KCAL, (0, 20000)),
    f"{HK}RestingHeartRate": ("vitals", "resting_hr", MEAN, {"count/min": 1}, (20, 200)),
    f"{HK}OxygenSaturation": ("vitals", "spo2", MEAN, {"%": 100}, (50, 100)),
    f"{HK}RespiratoryRate": ("vitals", "respiration", MEAN, {"count/min": 1}, (3, 60)),
    f"{HK}VO2Max": ("vitals", "vo2max", LAST, {"mL/min·kg": 1, "ml/(kg*min)": 1, "mL/(kg·min)": 1}, (10, 100)),
    f"{HK}BloodPressureSystolic": ("vitals", "systolic", MEAN, {"mmHg": 1}, (50, 260)),
    f"{HK}BloodPressureDiastolic": ("vitals", "diastolic", MEAN, {"mmHg": 1}, (30, 160)),
    f"{HK}BodyMass": ("body", "weight", LAST, {"kg": 1, "lb": 0.45359237, "g": 0.001}, (2, 400)),
    f"{HK}BodyFatPercentage": ("body", "body_fat", LAST, {"%": 100}, (2, 75)),
    f"{HK}DietaryWater": ("nutrition", "water_ml", SUM, {"mL": 1, "L": 1000, "fl_oz_us": 29.5735}, (0, 20000)),
    f"{HK}DietaryEnergyConsumed": ("nutrition", "energy_kcal", SUM, KCAL, (0, 20000)),
}
SLEEP_TYPE = "HKCategoryTypeIdentifierSleepAnalysis"
SLEEP_STAGES = {
    "HKCategoryValueSleepAnalysisAsleep": "asleep",
    "HKCategoryValueSleepAnalysisAsleepUnspecified": "asleep",
    "HKCategoryValueSleepAnalysisAsleepCore": "core",
    "HKCategoryValueSleepAnalysisAsleepDeep": "deep",
    "HKCategoryValueSleepAnalysisAsleepREM": "rem",
    "HKCategoryValueSleepAnalysisAwake": "awake",
}
DURATION = {"min": 1, "s": 1 / 60, "hr": 60, "h": 60}


def moment(text: str) -> datetime | None:
    """Apple's "2024-01-15 07:31:00 +0100": the moment with the offset of the device at the time."""
    try:
        return datetime.strptime(text, "%Y-%m-%d %H:%M:%S %z")
    except (TypeError, ValueError):
        return None


def pseudonym(name: str) -> str:
    return "s-" + hashlib.sha256((name or "").encode("utf-8")).hexdigest()[:8]


class _Forbidden(Exception):
    pass


class Reader:
    """Sums up the export per data type, day, value and source while expat streams through it."""

    def __init__(self):
        # data type -> day -> key -> source -> numbers
        self.days = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
        self.seen_bp: set = set()
        self.health_data = False
        self.counted = 0

    def start(self, name, attrs):
        if name == "HealthData":
            self.health_data = True
        elif name == "Record":
            self.counted += 1
            kind = attrs.get("type", "")
            if kind in QUANTITIES:
                self._quantity(kind, attrs)
            elif kind == SLEEP_TYPE:
                self._sleep(attrs)
        elif name == "Workout":
            self._workout(attrs)

    def _quantity(self, kind, attrs):
        data_type, key, how, units, (low, high) = QUANTITIES[kind]
        at = moment(attrs.get("startDate"))
        factor = units.get(attrs.get("unit", ""))
        try:
            value = float(attrs.get("value", "")) * factor if factor is not None else None
        except ValueError:
            value = None
        if at is None or value is None or not low <= value <= high:
            return
        source = pseudonym(attrs.get("sourceName", ""))
        if key in ("systolic", "diastolic"):  # inside the blood pressure correlation and on its own: once
            mark = (key, source, attrs.get("startDate"))
            if mark in self.seen_bp:
                return
            self.seen_bp.add(mark)
        slot = self.days[data_type][at.date().isoformat()][key].setdefault(source, {})
        if how == SUM:
            slot["sum"] = slot.get("sum", 0) + value
        elif how == MEAN:
            slot["total"], slot["n"] = slot.get("total", 0) + value, slot.get("n", 0) + 1
        elif slot.get("at", "") <= at.isoformat():
            slot["last"], slot["at"] = value, at.isoformat()

    def _sleep(self, attrs):
        stage = SLEEP_STAGES.get(attrs.get("value", ""))
        start, end = moment(attrs.get("startDate")), moment(attrs.get("endDate"))
        if stage is None or start is None or end is None or not timedelta(0) < end - start < timedelta(hours=24):
            return
        day = (end + timedelta(hours=6)).date().isoformat()  # the day of waking up
        slot = self.days["sleep"][day]["stages"].setdefault(pseudonym(attrs.get("sourceName", "")), {})
        slot[stage] = slot.get(stage, 0) + (end - start).total_seconds() / 60

    def _workout(self, attrs):
        start = moment(attrs.get("startDate"))
        factor = DURATION.get(attrs.get("durationUnit", "min"))
        try:
            minutes = float(attrs.get("duration", "")) * factor if factor else None
        except ValueError:
            minutes = None
        if start is None or minutes is None or not 0 < minutes < 24 * 60:
            return
        slot = self.days["workouts"][start.date().isoformat()]["training"].setdefault(
            pseudonym(attrs.get("sourceName", "")), {}
        )
        slot["minutes"] = slot.get("minutes", 0) + minutes
        slot["count"] = slot.get("count", 0) + 1
        energy_factor = KCAL.get(attrs.get("totalEnergyBurnedUnit", ""))
        try:
            energy = float(attrs.get("totalEnergyBurned", "")) * energy_factor if energy_factor else None
        except ValueError:
            energy = None
        if energy is not None and 0 <= energy < 20000:
            slot["kcal"] = slot.get("kcal", 0) + energy


def _refuse(*_args):
    raise _Forbidden


def read(stream) -> Reader:
    """Stream through export.xml. Entity declarations are refused, external ones are never loaded."""
    reader = Reader()
    parser = expat.ParserCreate()
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.EntityDeclHandler = _refuse
    parser.UnparsedEntityDeclHandler = _refuse
    parser.ExternalEntityRefHandler = _refuse
    parser.StartElementHandler = reader.start
    try:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            parser.Parse(chunk, False)
        parser.Parse(b"", True)
    except _Forbidden:
        raise InvalidResponse(gettext_noop("the file declares entities; that is not an Apple Health export")) from None
    except expat.ExpatError:
        raise InvalidResponse(gettext_noop("the export file is damaged")) from None
    if not reader.health_data:
        raise InvalidResponse(gettext_noop("this does not look like an Apple Health export"))
    return reader


def _rounded(found: dict) -> dict:
    return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in found.items()}


class AppleHealthSource(FileSource):
    needs = ()  # "+ Enter" (ADR-0166)
    icon = "file-heart"
    source = "apple_health"
    label = "Apple Health"
    summary = _("iPhone and Apple Watch: the export of the Health app as a file")
    version = "1"
    max_upload_bytes = 4 * 1024**3
    upload_help = _(
        "In the Health app on the iPhone tap your picture or initials at the top right, then “Export All "
        "Health Data”. The ZIP file can be large; uploading it over Wi-Fi is best. Days you uploaded "
        "before are updated, nothing is counted twice."
    )
    upload_steps = (
        _("Open the Health app on the iPhone and tap your picture or initials at the top right."),
        _("Choose “Export All Health Data” and wait until the file is ready."),
        _("Save the file “export.zip” in “Files” (or send it to your computer)."),
        _("Upload the ZIP file below."),
    )
    data_types = {
        t.name: t
        for t in (
            DataType(
                "activity",
                _("Steps and active energy"),
                Capabilities(manual_import=True),
                domains=("activity",),
                description=_("Steps and active energy of each day, from the iPhone or the Watch (not added up)."),
            ),
            DataType(
                "vitals",
                _("Heart, breathing and blood pressure"),
                Capabilities(manual_import=True),
                domains=("vitals",),
                description=_("Resting heart rate, blood oxygen, breathing rate, VO2 max and blood pressure, per day."),
            ),
            DataType(
                "body",
                _("Weight and body fat"),
                Capabilities(manual_import=True),
                domains=("body",),
                description=_("The last weight and body fat of each day."),
            ),
            DataType(
                "sleep",
                _("Sleep"),
                Capabilities(manual_import=True),
                domains=("sleep",),
                description=_("Sleep of each night with its stages (core, deep, REM) and the time awake."),
            ),
            DataType(
                "nutrition",
                _("Water and energy intake"),
                Capabilities(manual_import=True),
                domains=("nutrition",),
                description=_("What you drank and the energy you entered in apps that write into Health."),
            ),
            DataType(
                "workouts",
                _("Workouts"),
                Capabilities(manual_import=True),
                domains=("training",),
                description=_("Minutes and energy of the workouts of each day."),
            ),
        )
    }

    def import_archive(self, archive, device_tz: str) -> FileImport:
        found = [p for p in archive.paths if posixpath.basename(p).lower() == "export.xml"]
        if not found:
            raise InvalidResponse(gettext_noop("this does not look like an Apple Health export"))
        with archive.stream(found[0], MAX_XML_BYTES) as stream:
            reader = read(stream)
        records = {}
        for data_type, days in reader.days.items():
            records[data_type] = [
                Record(
                    key=day,
                    payload={
                        "day": day,
                        "values": {
                            key: {source: _rounded(numbers) for source, numbers in by_source.items()}
                            for key, by_source in values.items()
                        },
                    },
                )
                for day, values in sorted(days.items())
            ]
        if not any(records.values()):
            raise InvalidResponse(gettext_noop("the export holds none of the values that can be read"))
        return FileImport(
            account_id=ACCOUNT, device_label="Apple Health", files={}, records=records, ignored=len(archive.paths) - 1
        )
