"""
Reading laboratory values from a report (ADR-0044), in the worker.

1. Text: a PDF from a laboratory usually carries its text; pypdfium2 reads
   it. A scan or a photo has none: its pages are rendered as pictures and
   read by Tesseract (German), a program called with a time limit.
2. Parsing: a line that starts with a name of the catalogue (or a usual
   abbreviation on German reports) and goes on with a number is a
   candidate: value, unit, reference range. Units are matched to the
   catalogue's units; an unknown unit is shown, never guessed.
3. Nothing is stored as a value here. The person sees the candidates next
   to the document, corrects them and takes them over (documents.views).

The document is untrusted input: few pages, a time limit per page, and the
worker has no way to show anything it read to anyone but the person.
"""

from __future__ import annotations

import io
import logging
import re
import subprocess
from datetime import date

from django.db import transaction
from django.utils import timezone

from core.routers import DATABASE

logger = logging.getLogger("kindly.documents")

MAX_PAGES = 6
OCR_SECONDS = 60
MIN_TEXT = 40  # characters per page below which a PDF page counts as a scan

# Usual names on German reports -> catalogue code. The catalogue's own names
# (German and English) are added at runtime.
SYNONYMS = {
    "loinc:4548-4": ["hba1c", "hb a1c", "hba 1c", "glykohämoglobin", "hämoglobin a1c"],
    "loinc:1558-6": [
        "glucose nüchtern",
        "glukose nüchtern",
        "nüchternglukose",
        "nüchternblutzucker",
        "blutzucker nüchtern",
    ],
    "loinc:2345-7": ["glucose", "glukose", "blutzucker"],
    "loinc:2093-3": ["cholesterin gesamt", "gesamtcholesterin", "cholesterin", "cholesterol"],
    "loinc:2085-9": ["hdl-cholesterin", "hdl cholesterin", "hdl"],
    "loinc:13457-7": ["ldl-cholesterin berechnet", "ldl berechnet", "ldl (friedewald)"],
    "loinc:2089-1": ["ldl-cholesterin", "ldl cholesterin", "ldl"],
    "loinc:43396-1": ["non-hdl-cholesterin", "non-hdl"],
    "loinc:11054-4": ["ldl/hdl-quotient", "ldl/hdl quotient", "ldl/hdl"],
    "loinc:2571-8": ["triglyceride", "triglyzeride"],
    "loinc:2160-0": ["kreatinin", "creatinin"],
    "loinc:3084-1": ["harnsäure"],
    "loinc:1742-6": ["gpt", "alat", "alt"],
    "loinc:1920-8": ["got", "asat", "ast"],
    "loinc:2324-2": ["gamma-gt", "gamma gt", "γ-gt", "ggt"],
    "loinc:2823-3": ["kalium"],
    "loinc:2951-2": ["natrium"],
    "loinc:3016-3": ["tsh basal", "tsh"],
    "loinc:2276-4": ["ferritin"],
    "loinc:718-7": ["hämoglobin", "haemoglobin", "hb"],
    "loinc:6690-2": ["leukozyten", "leukocyten", "leukos", "wbc"],
    "loinc:777-3": ["thrombozyten", "thrombocyten", "thrombos", "plt"],
    "loinc:1988-5": ["c-reaktives protein", "crp"],
    "loinc:62292-8": ["25-oh-vitamin d", "25-oh-vitamin-d", "vitamin d3", "vitamin d", "25-oh-d"],
    "loinc:6768-6": ["alkalische phosphatase", "ap"],
    "loinc:62238-1": ["egfr (ckd-epi)", "gfr (ckd-epi)", "egfr", "gfr"],
    "loinc:2498-4": ["eisen"],
    "loinc:2885-2": ["gesamteiweiß", "gesamteiweiss", "eiweiß gesamt", "gesamtprotein"],
    "loinc:2132-9": ["vitamin b12", "cobalamin"],
}

# Ways units are written on reports -> the catalogue's notation.
UNITS = {
    "mg/dl": "mg/dL",
    "g/dl": "g/dL",
    "mmol/l": "mmol/L",
    "µmol/l": "umol/L",
    "umol/l": "umol/L",
    "mg/l": "mg/L",
    "u/l": "U/L",
    "iu/l": "U/L",
    "ng/ml": "ng/mL",
    "µg/l": "ug/L",
    "ug/l": "ug/L",
    "pg/ml": "pg/mL",
    "µg/dl": "ug/dL",
    "ug/dl": "ug/dL",
    "g/l": "g/L",
    "nmol/l": "nmol/L",
    "pmol/l": "pmol/L",
    "mu/l": "m[IU]/L",
    "miu/l": "m[IU]/L",
    "µiu/ml": "m[IU]/L",
    "uiu/ml": "m[IU]/L",
    "µu/ml": "m[IU]/L",
    "/nl": "10*3/uL",
    "g/l (zellen)": "10*3/uL",
    "tsd/µl": "10*3/uL",
    "tsd/ul": "10*3/uL",
    "10^3/µl": "10*3/uL",
    "10^3/ul": "10*3/uL",
    "giga/l": "10*3/uL",
    "/µl": "/uL",
    "/ul": "/uL",
    "%": "%",
    "mmol/mol": "mmol/mol",
    "ml/min/1,73m²": "mL/min/{1.73_m2}",
    "ml/min/1.73m²": "mL/min/{1.73_m2}",
    "ml/min": "mL/min/{1.73_m2}",
}

NUMBER = r"[<>]?\s?\d+(?:[.,]\d+)?"
DATE = re.compile(
    r"(?:entnahme|abnahme|probenentnahme|eingang|datum)\D{0,25}(\d{1,2})\.(\d{1,2})\.(\d{2,4})", re.IGNORECASE
)
PREVIOUS = re.compile(r"(\d+(?:[.,]\d+)?)\s+(\d{1,2})\.(\d{1,2})\.(\d{2,4})\b")
RANGE = re.compile(r"(\d+(?:[.,]\d+)?)\s*[-–]\s*(\d+(?:[.,]\d+)?)")
BELOW = re.compile(r"(?:<|unter|bis)\s*(\d+(?:[.,]\d+)?)", re.IGNORECASE)
ABOVE = re.compile(r"(?:>|über|ab)\s*(\d+(?:[.,]\d+)?)", re.IGNORECASE)


def _number(text: str) -> float | None:
    """German reports; an ambiguous "1.234" is left out rather than guessed (I18N-02)."""
    from core.numbers import parse_or_none

    return parse_or_none(text.replace("<", "").replace(">", "").strip(), language="de")


# --- Text ---------------------------------------------------------------------------------------------


def _ocr(png: bytes) -> str:
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "deu", "--psm", "6"],
        input=png,
        capture_output=True,
        timeout=OCR_SECONDS,
        check=False,
    )
    return result.stdout.decode("utf-8", "replace")


MAX_PAGE_PIXELS = 25_000_000  # an A4 page at 200 dpi has about 3.9 million


def render_scale(width: float, height: float) -> float:
    """200 dpi, but never more than MAX_PAGE_PIXELS: a page of a few hundred bytes could ask for a bitmap of
    several GB (test of 2026-12-07, U-3)."""
    import math

    area = max(width * height, 1.0)
    return min(200 / 72, math.sqrt(MAX_PAGE_PIXELS / area))


def text_of(data: bytes, mime: str) -> tuple[str, str]:
    """(text, method) of a document: "text" when the PDF carries it, "ocr"
    when pages had to be read as pictures."""
    if mime != "application/pdf":
        from PIL import Image

        with Image.open(io.BytesIO(data)) as image:
            out = io.BytesIO()
            image.convert("L").save(out, "PNG")
        return _ocr(out.getvalue()), "ocr"
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(data)
    try:
        texts, method = [], "text"
        for index in range(min(len(pdf), MAX_PAGES)):
            page = pdf[index]
            text = page.get_textpage().get_text_range()
            if len(text.strip()) < MIN_TEXT:
                bitmap = page.render(scale=render_scale(*page.get_size())).to_pil().convert("L")
                out = io.BytesIO()
                bitmap.save(out, "PNG")
                text, method = _ocr(out.getvalue()), "ocr"
            texts.append(text)
        return "\n".join(texts), method
    finally:
        pdf.close()


# --- Parsing ------------------------------------------------------------------------------------------


def _aliases(concepts: dict) -> list[tuple[str, str]]:
    """(alias, code), longest first, so that "hba1c" wins over "hb"."""
    found = {}
    for code, concept in concepts.items():
        for name in (concept.name_de, concept.name_en):
            found.setdefault(name.lower(), code)
    for code, names in SYNONYMS.items():
        if code in concepts:
            for name in names:
                found.setdefault(name, code)
    return sorted(found.items(), key=lambda item: -len(item[0]))


def _unit(text: str, concept) -> tuple[str, bool]:
    """(unit in catalogue notation, known for this value)."""
    # Greek mu (μ, U+03BC) and the micro sign (µ, U+00B5) look alike; reports use both
    token = text.strip().lower().replace(" ", "").replace("\u03bc", "\u00b5")
    for written, unit in sorted(UNITS.items(), key=lambda item: -len(item[0])):
        if token.startswith(written.replace(" ", "")):
            units = [concept.unit, *concept.alt_units]
            return (unit, True) if unit in units else (unit, False)
    return (concept.unit, False)


VALUE_LINE = re.compile(
    r"^([A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß0-9 .\-()/]{1,38}?)\s+[<>]?\d+(?:[.,]\d+)?\s*"
    r"(?:[a-zA-Zµ%/]|$)"
)


def parse(text: str, concepts: dict) -> dict:
    """Candidates from the text of a report: {"sampled_on", "items": [...]}."""
    aliases = _aliases(concepts)
    items, seen, skipped = [], set(), []
    for raw in text.splitlines():
        line = " ".join(raw.split())
        lower = line.lower()
        if not any(lower.startswith(alias) for alias, _code in aliases):
            # a line like "Estradiol 85 pg/ml": a value kindly does not know is named, not dropped silently (UXP-15)
            looks = VALUE_LINE.match(line)
            if looks and len(skipped) < 12:
                skipped.append(looks.group(1).strip()[:40])
            continue
        for alias, code in aliases:
            if not lower.startswith(alias):
                continue
            rest = line[len(alias) :]
            if rest[:1].isalnum():  # "hb" must not take "hba1c" or "hbsag"
                continue
            match = re.search(NUMBER, rest)
            if match is None or code in seen:
                break
            value = _number(match.group(0))
            if value is None:
                break
            after = rest[match.end() :]
            concept = concepts[code]
            unit, unit_ok = _unit(after, concept)
            low = high = None
            span = RANGE.search(after)
            previous = []
            if span:
                low, high = _number(span.group(1)), _number(span.group(2))
                # earlier values for comparison, as many reports print them: "5230 20.01.25" (request, 2026-12-07
                for number, dd, mm, yy in PREVIOUS.findall(after[span.end() :]):
                    year = int(yy) + (2000 if len(yy) == 2 else 0)
                    try:
                        when = date(year, int(mm), int(dd))
                    except ValueError:
                        continue
                    if _number(number) is not None:
                        previous.append({"value": _number(number), "date": when.isoformat()})
            else:
                below, above = BELOW.search(after), ABOVE.search(after)
                if below:
                    high = _number(below.group(1))
                elif above:
                    low = _number(above.group(1))
            canonical = concept.to_canonical(value, unit) if unit_ok else value
            items.append(
                {
                    "code": code,
                    "name": concept.name_de,
                    "value": value,
                    "unit": unit,
                    "unit_ok": unit_ok,
                    "previous": previous[:3],
                    "low": low,
                    "high": high,
                    "plausible": bool(unit_ok and concept.plausible(canonical)),
                    "line": line[:160],
                }
            )
            seen.add(code)
            break
    sampled = None
    found = DATE.search(text)
    if found:
        day, month, year = (int(x) for x in found.groups())
        year += 2000 if year < 100 else 0
        try:
            sampled = date(year, month, day)
        except ValueError:
            sampled = None
    return {
        "sampled_on": sampled.isoformat() if sampled and sampled <= date.today() else None,
        "items": items,
        "skipped": skipped,
    }


# --- Worker -------------------------------------------------------------------------------------------


def pending(limit: int = 5) -> list[tuple[int, object]]:
    from .models import Document

    return list(
        Document.objects.filter(extraction__status="pending")
        .order_by("created_at")
        .values_list("pk", "subject_id")[:limit]
    )


def read(document_id: int, subject_id) -> bool:
    from core.rls import session_subject
    from health.models import Concept

    from . import store
    from .models import Document

    with session_subject(subject_id):
        document = Document.objects.filter(pk=document_id, extraction__status="pending").first()
        if document is None:
            return False
        concepts = {c.code: c for c in Concept.objects.filter(domains__contains=["lab"], kind="quantity")}
        try:
            data, _note = store.opened(document)
            text, method = text_of(data, document.mime)
            found = parse(text, concepts)
            extraction = {
                "status": "found" if found["items"] else "none",
                "method": method,
                **found,
                "read_at": timezone.now().isoformat(timespec="seconds"),
            }
        except Exception as exc:  # noqa: BLE001 - one document must not stop the worker
            logger.warning("reading a laboratory report failed: %s", type(exc).__name__)
            extraction = {"status": "failed", "read_at": timezone.now().isoformat(timespec="seconds")}
        with transaction.atomic(using=DATABASE):
            Document.objects.filter(pk=document_id).update(extraction=extraction)
    return True


def process_pending() -> int:
    done = 0
    for document_id, subject_id in pending():
        done += read(document_id, subject_id)
    return done
