"""
LibreView export (Zielgruppen Z11, ADR-0133): the CSV that LibreView offers for download ("Glukosedaten
herunterladen"), uploaded through the file inbox (ADR-0011). No unofficial interface to Abbott. Parsed in the
worker, never in the web process.

The file starts with one line about the export, then the header: device, serial number, device timestamp, record
type (0 history every 15 minutes, 1 scan), glucose of the history and of the scan, in mg/dL or mmol/L. Headers in
German and English are understood. One record per day: {"day", "unit": "mg/dL", "values": [["HH:MM", value]]}.
"""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import datetime

from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from ..adapters import Capabilities, DataType, FileImport, FileSource, InvalidResponse, Record

PATH = "libreview.csv"
MMOL = 18.0182  # mg/dL per mmol/L
SERIAL = ("seriennummer", "serial number")
STAMP = ("gerätezeitstempel", "device timestamp")
KIND = ("aufzeichnungstyp", "record type")
HISTORY = ("glukosewert-verlauf", "historic glucose")
SCAN = ("glukose-scan", "scan glucose")


def _column(header: list[str], names) -> int | None:
    for i, title in enumerate(header):
        lowered = title.strip().lower()
        if any(lowered.startswith(n) for n in names):
            return i
    return None


def _stamp(text: str) -> datetime | None:
    for pattern in ("%d-%m-%Y %H:%M", "%d.%m.%Y %H:%M", "%m-%d-%Y %I:%M %p", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(text.strip(), pattern)
        except ValueError:
            continue
    return None


def _number(text: str) -> float | None:
    from core.numbers import parse_or_none

    return parse_or_none(text.strip(), language="de" if "," in text else "en")


class LibreViewSource(FileSource):
    needs = ("glucose",)  # "+ Enter" (ADR-0166)
    icon = "droplets"
    source = "libreview"
    label = "LibreView (FreeStyle Libre)"
    summary = _("Glucose sensor: the export from LibreView as a file")
    version = "1"
    max_upload_bytes = 20 * 1024**2
    upload_help = _("In LibreView choose “Download glucose data” and upload the CSV file here.")
    upload_steps = (
        _("Sign in at LibreView in the browser (on a computer is easiest)."),
        _("Choose “Download glucose data” and save the CSV file."),
        _("Upload the file below."),
    )
    data_types = {
        "glucose": DataType(
            "glucose",
            _("Glucose"),
            Capabilities(manual_import=True),
            domains=("glucose",),
            description=_("Your glucose course every 15 minutes and your scans, per day."),
        ),
    }

    def single_file(self, head: bytes) -> str | None:
        text = head[:4096].decode("utf-8-sig", errors="replace").lower()
        if any(s in text for s in SERIAL) and ("glukose" in text or "glucose" in text):
            return PATH
        return None

    def import_archive(self, archive, device_tz: str) -> FileImport:
        members = [p for p in archive.paths if p.lower().endswith(".csv")]
        if not members:
            raise InvalidResponse(gettext_noop("this does not look like a LibreView export"))
        days: dict = defaultdict(dict)
        serials, unit = set(), "mg/dL"
        for member in members:
            text = archive.read(member).decode("utf-8-sig", errors="replace")
            rows = list(csv.reader(io.StringIO(text), delimiter="," if text.count(",") >= text.count(";") else ";"))
            header_at = next((i for i, r in enumerate(rows[:5]) if _column(r, SERIAL) is not None), None)
            if header_at is None:
                raise InvalidResponse(gettext_noop("this does not look like a LibreView export"))
            header = rows[header_at]
            col = {
                k: _column(header, n)
                for k, n in (("serial", SERIAL), ("stamp", STAMP), ("kind", KIND), ("history", HISTORY), ("scan", SCAN))
            }
            if col["stamp"] is None or (col["history"] is None and col["scan"] is None):
                raise InvalidResponse(gettext_noop("this does not look like a LibreView export"))
            mmol = "mmol" in " ".join(header).lower()
            unit = "mg/dL"
            for row in rows[header_at + 1 :]:
                if len(row) <= max(c for c in col.values() if c is not None):
                    continue
                moment = _stamp(row[col["stamp"]])
                kind = row[col["kind"]].strip() if col["kind"] is not None else ""
                value = None
                if kind in ("0", "") and col["history"] is not None:
                    value = _number(row[col["history"]])
                if value is None and kind in ("1", "") and col["scan"] is not None:
                    value = _number(row[col["scan"]])
                if moment is None or value is None:
                    continue
                if mmol:
                    value = round(value * MMOL)
                if not 20 <= value <= 600:
                    continue
                if col["serial"] is not None and row[col["serial"]].strip():
                    serials.add(row[col["serial"]].strip())
                days[moment.date()][moment.strftime("%H:%M")] = value
        if not days:
            raise InvalidResponse(gettext_noop("the file holds no glucose values"))
        if len(serials) > 1:
            raise InvalidResponse(gettext_noop("the file holds values of several sensors; please export one at a time"))
        records = [
            Record(
                key=day.isoformat(),
                payload={"day": day.isoformat(), "unit": unit, "values": [list(v) for v in sorted(values.items())]},
            )
            for day, values in sorted(days.items())
        ]
        return FileImport(
            account_id=next(iter(serials), ""),
            device_label="FreeStyle Libre",
            files={PATH: members[0]},
            records={"glucose": records},
        )
