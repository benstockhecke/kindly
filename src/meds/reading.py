"""
The worker's part of package photos and lookups (ADR-0065).

1. Reading: the photo is read by Tesseract (German, sparse text: a package
   has words scattered over it), the lines that look like words are kept,
   largest print first, encrypted, for the person to tap the product name.
2. Looking up: the confirmed product name is searched on the web
   (meds.lookup); the suggestion is stored encrypted for the person.

Both run in the person's context like every job; a failure marks the one
item and never stops the worker. Nothing read or found is logged.
"""

from __future__ import annotations

import io
import logging
import re
import subprocess

from django.db import transaction

from core import notes
from core.routers import DATABASE

logger = logging.getLogger("kindly.meds")

OCR_SECONDS = 30
MAX_LINES = 12
WORDISH = re.compile(r"[A-Za-zÄÖÜäöüß]{3,}")


def ocr(jpeg: bytes) -> str:
    """Tesseract's word table (TSV): words with their line and height."""
    from PIL import Image

    with Image.open(io.BytesIO(jpeg)) as image:
        out = io.BytesIO()
        image.convert("L").save(out, "PNG")
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "deu", "--psm", "11", "tsv"],
        input=out.getvalue(),
        capture_output=True,
        timeout=OCR_SECONDS,
        check=False,
    )
    return result.stdout.decode("utf-8", "replace")


def lines_of(tsv: str) -> list[str]:
    """Lines that look like words, the largest print first: the product
    name is usually the biggest text on a package."""
    rows = [r.split("\t") for r in tsv.splitlines()[1:]]
    lines: dict = {}
    for r in rows:
        if len(r) < 12 or r[0] != "5" or not r[11].strip():
            continue
        try:
            confidence, height = float(r[10]), int(r[9])
        except ValueError:
            continue
        if confidence < 40:
            continue
        key = (r[2], r[3], r[4])  # block, paragraph, line
        words, tallest = lines.get(key, ([], 0))
        lines[key] = (words + [r[11].strip()], max(tallest, height))
    found, seen = [], set()
    for words, _height in sorted(lines.values(), key=lambda item: -item[1]):
        line = " ".join(words).strip(" |_-—.,;:'\"")
        letters = sum(c.isalnum() for c in line)
        if (
            len(line) >= 3
            and WORDISH.search(line)
            and letters >= 0.7 * len(line.replace(" ", ""))
            and line.lower() not in seen
        ):
            seen.add(line.lower())
            found.append(line[:80])
    return found[:MAX_LINES]


def ref_lines(photo) -> str:
    return f"medphoto-lines-{photo.uid}"


def ref_lookup(lookup) -> str:
    return f"medlookup-{lookup.uid}"


def read_photo(photo_id: int, subject_id) -> bool:
    from core.rls import session_subject

    from . import photo as P
    from .models import MedicationPhoto

    with session_subject(subject_id):
        found = MedicationPhoto.objects.filter(pk=photo_id, reading__status="pending").first()
        if found is None:
            return False
        try:
            lines = lines_of(ocr(P.opened(found)))
            reading = {
                "status": "done",
                "box": notes.encrypt({"lines": lines}, subject_id=subject_id, ref=ref_lines(found)),
            }
        except Exception as exc:  # noqa: BLE001 - one photo must not stop the worker
            logger.warning("reading a package failed: %s", type(exc).__name__)
            reading = {"status": "failed"}
        with transaction.atomic(using=DATABASE):
            MedicationPhoto.objects.filter(pk=photo_id).update(reading=reading)
    return True


def run_lookup(lookup_id: int, subject_id) -> bool:
    from core.rls import session_subject

    from . import lookup as L
    from .models import MedicationLookup

    with session_subject(subject_id):
        found = MedicationLookup.objects.filter(pk=lookup_id, status=MedicationLookup.PENDING).first()
        if found is None:
            return False
        box = notes.decrypt(found.box, subject_id=subject_id, ref=ref_lookup(found))
        try:
            if box.get("pzn"):  # from the package's barcode (ADR-0174)
                result = L.look_up_pzn(box["pzn"])
                status = MedicationLookup.FOUND if result["name"] else MedicationLookup.NONE
            elif box.get("image"):  # a photo of the package's front, read here and then dropped (ADR-0174)
                import base64

                lines = lines_of(ocr(base64.b64decode(box.pop("image"))))
                result = {**L.look_up_photo(lines, searching=box.pop("search", False)), "lines": lines}
                status = MedicationLookup.FOUND if result["name"] else MedicationLookup.NONE
            else:
                result = L.look_up(box["query"])
                status = MedicationLookup.FOUND if result["active"] else MedicationLookup.NONE
            box.update(result)
        except L.Unavailable:
            status = MedicationLookup.UNAVAILABLE
        except Exception as exc:  # noqa: BLE001
            logger.warning("product lookup failed: %s", type(exc).__name__)
            status = MedicationLookup.FAILED
        box.pop("image", None)  # the photo is never kept here, also when reading failed
        with transaction.atomic(using=DATABASE):
            MedicationLookup.objects.filter(pk=lookup_id).update(
                status=status, box=notes.encrypt(box, subject_id=subject_id, ref=ref_lookup(found))
            )
    return True


def process_pending(limit: int = 5) -> int:
    from .models import MedicationLookup, MedicationPhoto

    done = 0
    for photo_id, subject_id in list(
        MedicationPhoto.objects.filter(reading__status="pending")
        .order_by("created_at")
        .values_list("pk", "subject_id")[:limit]
    ):
        done += read_photo(photo_id, subject_id)
    for lookup_id, subject_id in list(
        MedicationLookup.objects.filter(status=MedicationLookup.PENDING)
        .order_by("created_at")
        .values_list("pk", "subject_id")[:limit]
    ):
        done += run_lookup(lookup_id, subject_id)
    return done
