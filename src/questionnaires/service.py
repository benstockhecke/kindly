"""Filling in a questionnaire and its results over time (ADR-0050)."""

from __future__ import annotations

import uuid
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from core.routers import DATABASE
from health.manual import ACCOUNT, SOURCE
from health.mapping import map_pending
from health.models import Observation
from sources.models import RawRecord
from sources.sync import payload_hash

from .instruments import INSTRUMENTS, ITEMS, URGES, offered, options

VERSION = 1


def _record(subject_id, data_type, key, payload, now):
    return RawRecord.objects.create(
        subject_id=subject_id,
        source=SOURCE,
        external_account_id=ACCOUNT,
        data_type=data_type,
        source_key=key,
        payload=payload,
        payload_sha256=payload_hash(payload),
        occurred_at=now,
        occurred_tz=timezone.get_current_timezone_name(),
        first_seen_at=now,
        last_seen_at=now,
    )


def read_answers(instrument, post) -> dict | None:
    """{item: value} when every item has a valid answer, else None."""
    found = {}
    for item in instrument.items:
        try:
            value = int(post.get(f"item-{item.key}", "").strip())
        except ValueError:
            return None
        if item.days:  # a number of days (MIDAS)
            if not 0 <= value <= item.days:
                return None
        elif value not in {v for v, _ in options(instrument, item)}:
            return None
        found[item.key] = value
    return found


def submit(subject_id, key: str, answers: dict) -> dict:
    instrument = INSTRUMENTS[key]
    now = timezone.now()
    base = {
        "instrument": key,
        "version": VERSION,
        "at": timezone.localtime(now).isoformat(timespec="seconds"),
        "tz": timezone.get_current_timezone_name(),
    }
    total = instrument.score(answers)
    subscales = {c: sum(answers[k] for k in keys) for c, keys in instrument.subscales.items()}
    ident = uuid.uuid4()
    with transaction.atomic(using=DATABASE):
        records = [
            _record(
                subject_id, f"q_{instrument.group}", f"q-{ident}", {**base, "total": total, "subscales": subscales}, now
            ),
            _record(subject_id, ITEMS, f"q-{ident}-items", {**base, "answers": answers}, now),
        ]
        if instrument.safety:
            records.append(
                _record(subject_id, URGES, f"q-{ident}-safety", {**base, "value": answers[instrument.safety]}, now)
            )
        map_pending(RawRecord.objects.filter(pk__in=[r.pk for r in records]))
    return {"total": total, "safety": answers.get(instrument.safety, 0) if instrument.safety else 0}


def history(subject_id, key: str, limit: int = 24) -> list[dict]:
    """Earlier scores, newest first, with the band and the change against the
    one before (clear when at least the instrument's reliable change)."""
    from core.medical import allowed

    instrument = INSTRUMENTS[key]
    bands = allowed("questionnaire_bands", subject_id)  # the severity is a medical part (ADR-0145)
    rows = list(
        Observation.objects.filter(subject_id=subject_id, concept_id=instrument.concept)
        .order_by("-start", "-day", "-id")
        .values("day", "value", "start")[: limit + 1]
    )
    found = []
    for i, row in enumerate(rows[:limit]):
        score = round(float(row["value"]))
        before = round(float(rows[i + 1]["value"])) if i + 1 < len(rows) else None
        change = score - before if before is not None else None
        found.append(
            {
                "day": row["day"],
                "score": score,
                "band": instrument.band(score) if bands else "",
                "change": change,
                "clear": change is not None and abs(change) >= instrument.rci,
            }
        )
    return found


def last_day(subject_id, key: str):
    row = (
        Observation.objects.filter(subject_id=subject_id, concept_id=INSTRUMENTS[key].concept).order_by("-day").first()
    )
    return row.day if row else None


def due(subject_id, key: str, every_days: int) -> bool:
    last = last_day(subject_id, key)
    return last is None or (timezone.localdate() - last).days >= every_days


def recent_answers(subject_id, key: str):
    """The single answers of the latest time (for the person only)."""
    record = (
        RawRecord.objects.filter(
            subject_id=subject_id, source=SOURCE, data_type=ITEMS, deleted_at__isnull=True, payload__instrument=key
        )
        .order_by("-occurred_at")
        .first()
    )
    return record.payload.get("answers") if record else None


def available(user) -> list:
    """The questionnaires a person sees: wellbeing always; those of women's
    health when that area is switched on; headaches and focus with their modules (ADR-0134)."""
    from core.modules import active

    on = active(user)
    groups = {"mind"} | ({"women"} if getattr(user, "womens_health", False) else set()) | ({"headache", "focus"} & on)
    return [i for i in offered().values() if i.group in groups]


def since(days: int):
    return timezone.localdate() - timedelta(days=days)
