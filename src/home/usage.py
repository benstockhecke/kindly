"""
What the person noted lately, per tile of "+ Enter" (ADR-0166): how often in the last 14 days ("Recent", E2) and
when today (the status, E3). Only from what is stored anyway: the own raw records (source "kindly") and the
medications taken. No clicks are counted, nowhere.

The moment of an entry is when it was made (``first_seen_at``), in the person's time zone: an entry at 23:30 the
evening before is not one of today, a sleep diary noted this morning for last night is.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from django.db.models import Max
from django.db.models.fields.json import KT
from django.utils import timezone

from health.manual import LAB_RESULT, MEASUREMENT, SOURCE
from sources.models import ImportRun, RawRecord

DAYS = 14
SYSTOLIC = "loinc:8480-6"
DIARY = {"mind_general", "mind_tension", "mind_activation"}
PARTS = {"q_items", "q_urges"}  # parts of a questionnaire, not one of their own


def key_of(data_type: str, blood_pressure: bool = False, hot_flushes: bool = False) -> str | None:
    """The tile of "+ Enter" an own raw record belongs to (hubs.ENTRIES), or None."""
    if data_type in DIARY:
        return "diary"
    if data_type == "mind_pain":
        return "pain"
    if data_type == "mind_stress":
        return "stress"
    if data_type == "illness_day":
        return "illness"
    if data_type.startswith("q_") and data_type not in PARTS:
        return "questionnaire"
    if data_type == MEASUREMENT:
        return "body"
    if data_type == LAB_RESULT:
        return "lab"
    if data_type.startswith("entry_"):
        return "blood_pressure" if blood_pressure else "value"
    if data_type == "sleep_diary":
        return "sleep_diary"
    if data_type == "men_day":
        return "men"
    if data_type == "women_day":
        return "menopause" if hot_flushes else "cycle"
    return None


def entry_usage(subject_id, now: datetime | None = None) -> dict:
    """{key: {"count", "latest" (a timestamp), "today" ("07:40" or None), "done", "due"}}: one query over the own
    raw records of the last 14 days, one over the medications taken, and the plan of today's medications."""
    from meds import service as meds
    from meds.models import TAKEN, MedicationEvent

    now = now or timezone.now()
    today = timezone.localtime(now).date()
    since = now - timedelta(days=DAYS)
    found: dict = {}

    def note(key: str | None, moment: datetime) -> None:
        if key is None:
            return
        entry = found.setdefault(key, {"count": 0, "latest": 0.0, "today": None, "done": None, "due": None})
        entry["count"] += 1
        entry["latest"] = max(entry["latest"], moment.timestamp())
        local = timezone.localtime(moment)
        if local.date() == today and (entry["today"] is None or local.strftime("%H:%M") > entry["today"]):
            entry["today"] = local.strftime("%H:%M")

    rows = (
        RawRecord.objects.filter(
            subject_id=subject_id,
            source=SOURCE,
            deleted_at__isnull=True,
            first_seen_at__gte=since,
            first_seen_at__lte=now,
        )
        .annotate(
            systolic=KT(f"payload__values__{SYSTOLIC}"),
            hot=KT("payload__hot_flushes"),
            sweats=KT("payload__night_sweats"),
        )
        .values_list("data_type", "first_seen_at", "systolic", "hot", "sweats")
    )
    for data_type, moment, systolic, hot, sweats in rows:
        note(key_of(data_type, systolic is not None, hot is not None or sweats is not None), moment)
    for moment in MedicationEvent.objects.filter(
        subject_id=subject_id, kind=TAKEN, at__gte=since, at__lte=now
    ).values_list("at", flat=True):
        note("meds", moment)
    plan = meds.day_plan(subject_id, today)
    if plan:  # "✓" only when everything due is ticked off, else "2 of 3" (E3)
        entry = found.setdefault("meds", {"count": 0, "latest": 0.0, "today": None, "done": None, "due": None})
        entry["due"] = len(plan)
        entry["done"] = sum(1 for p in plan if p["state"] != "open")
    return found


def last_imports(subject_id, sources: list[str]) -> dict:
    """{source: the day of its last successful file import}, for the upload tiles."""
    if not sources:
        return {}
    rows = (
        ImportRun.objects.filter(
            subject_id=subject_id, source__in=sources, kind=ImportRun.Kind.UPLOAD, status=ImportRun.Status.SUCCESS
        )
        .values("source")
        .annotate(last=Max("finished_at"))
    )
    return {r["source"]: timezone.localtime(r["last"]).date().isoformat() for r in rows if r["last"]}
