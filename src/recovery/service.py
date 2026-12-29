"""
Recovery together with a counselling service (Zielgruppen Z10, ADR-0132).

* Only with KINDLY_RECOVERY (off until a data protection impact assessment and a legal review exist).
* Only together with counselling: the module can be switched on only while the person shares with a
  professional account of the kind "addiction counselling" (no entrance by self-marketing).
* No forecast of a relapse, anywhere.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from core import notes
from core.routers import DATABASE
from health.manual import ACCOUNT, SOURCE
from health.mapping import map_pending
from sources.models import RawRecord
from sources.sync import payload_hash

from .mappers import DATA_TYPE, USED

REF = "relapse-plan"


def _records(subject_id):
    return RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type=DATA_TYPE)


def save_used(subject_id, day: date, used: bool) -> None:
    key = f"recovery-{day.isoformat()}"
    payload = {"day": day.isoformat(), "used": 1 if used else 0}
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        _records(subject_id).filter(source_key=key).delete()
        record = RawRecord.objects.create(
            subject_id=subject_id,
            source=SOURCE,
            external_account_id=ACCOUNT,
            data_type=DATA_TYPE,
            source_key=key,
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=timezone.make_aware(datetime.combine(day, time(20, 0))),
            occurred_tz=timezone.get_current_timezone_name(),
            first_seen_at=now,
            last_seen_at=now,
        )
        map_pending(RawRecord.objects.filter(pk=record.pk))


def course(subject_id, today: date, days: int = 14) -> list[dict]:
    from goals.service import daily

    start = today - timedelta(days=days - 1)
    used = daily(subject_id, USED, start, today)
    craving = daily(subject_id, "kindly:mind.urge_substance", start, today)
    return [
        {"day": d, "used": used.get(d), "craving": craving.get(d)}
        for d in (today - timedelta(days=i) for i in range(days))
    ]


PLAN_SECTIONS = ("signs", "situations", "helps", "people", "after")


def plan(subject_id) -> dict:
    from mind import settings_store

    stored = settings_store.get(subject_id)
    if not stored.relapse:
        return {}
    try:
        return notes.decrypt(stored.relapse, subject_id=subject_id, ref=REF)
    except Exception:  # noqa: BLE001
        return {}


def save_plan(subject_id, values: dict) -> None:
    from mind import settings_store

    stored = settings_store.get(subject_id)
    found = {k: (values.get(k) or "").strip()[:3000] for k in PLAN_SECTIONS}
    stored.relapse = notes.encrypt(found, subject_id=subject_id, ref=REF) if any(found.values()) else {}
    stored.save(update_fields=["relapse", "updated_at"])
