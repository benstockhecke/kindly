"""
Activities of the topic "drive and mood" (behavioural activation, ADR-0042):
plan a small activity for a day, afterwards note whether it happened and
how much pleasure and sense of achievement it brought (0-10 each).

Each activity is a raw record of the data type "mind_activation"; its title
is free text and so encrypted (core.notes). The values (planned, done,
pleasure, achievement) are not: they are what a therapist may see when the
person shares "wellbeing".
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time

from django.db import transaction
from django.utils import timezone

from core import notes
from core.routers import DATABASE
from health.manual import ACCOUNT, SOURCE
from health.mapping import map_pending
from sources.models import RawRecord
from sources.sync import payload_hash

from .topics import LIFE_AREAS, TOPICS

DATA_TYPE = TOPICS["activation"].data_type
PLANNED, DONE, SKIPPED = "planned", "done", "skipped"


def plan(subject_id, title: str, day: date, area: str = "") -> RawRecord:
    key = f"act-{uuid.uuid4()}"
    payload = {
        "day": day.isoformat(),
        "area": area if area in LIFE_AREAS else "",
        "status": PLANNED,
        "title": notes.encrypt({"title": title.strip()[:200]}, subject_id=subject_id, ref=key),
    }
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        record = RawRecord.objects.create(
            subject_id=subject_id,
            source=SOURCE,
            external_account_id=ACCOUNT,
            data_type=DATA_TYPE,
            source_key=key,
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=timezone.make_aware(datetime.combine(day, time(12, 0))),
            occurred_tz=timezone.get_current_timezone_name(),
            first_seen_at=now,
            last_seen_at=now,
        )
        map_pending(RawRecord.objects.filter(pk=record.pk))
    return record


def _of(subject_id):
    return RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type=DATA_TYPE, deleted_at__isnull=True)


def finish(subject_id, key: str, *, done: bool, pleasure: int | None = None, mastery: int | None = None) -> bool:
    record = _of(subject_id).filter(source_key=key).first()
    if record is None:
        return False
    payload = dict(record.payload)
    payload["status"] = DONE if done else SKIPPED
    payload["pleasure"] = pleasure if done and pleasure is not None and 0 <= pleasure <= 10 else None
    payload["mastery"] = mastery if done and mastery is not None and 0 <= mastery <= 10 else None
    payload["finished_at"] = timezone.localtime().isoformat(timespec="minutes")
    # Raw records are never changed by the web process (ADR-0007): the
    # finished activity replaces the planned one.
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        occurred, tz = record.occurred_at, record.occurred_tz
        record.delete()
        created = RawRecord.objects.create(
            subject_id=subject_id,
            source=SOURCE,
            external_account_id=ACCOUNT,
            data_type=DATA_TYPE,
            source_key=key,
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=occurred,
            occurred_tz=tz,
            first_seen_at=now,
            last_seen_at=now,
        )
        map_pending(RawRecord.objects.filter(pk=created.pk))
    return True


def remove(subject_id, key: str) -> bool:
    found = _of(subject_id).filter(source_key=key)
    count = found.count()
    found.delete()
    return bool(count)


def listed(subject_id, start: date, end: date) -> list[dict]:
    found = []
    for record in _of(subject_id).filter(payload__day__gte=start.isoformat(), payload__day__lte=end.isoformat()):
        p = record.payload
        try:
            title = notes.decrypt(p["title"], subject_id=subject_id, ref=record.source_key)["title"]
        except Exception:  # noqa: BLE001 - shown as unreadable, never breaks the page
            title = "–"
        found.append(
            {
                "key": record.source_key,
                "day": date.fromisoformat(p["day"]),
                "title": title,
                "area": LIFE_AREAS.get(p.get("area"), ""),
                "status": p.get("status"),
                "pleasure": p.get("pleasure"),
                "mastery": p.get("mastery"),
            }
        )
    return sorted(found, key=lambda a: (a["day"], a["status"] != PLANNED, a["title"].lower()))
