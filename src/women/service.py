"""Settings and the day's entry of women's health (ADR-0053)."""

from __future__ import annotations

from datetime import date, datetime, time

from django.db import transaction
from django.utils import timezone

from core import notes
from core.routers import DATABASE
from health.manual import ACCOUNT, SOURCE
from health.mapping import map_pending
from sources.models import RawRecord
from sources.sync import payload_hash

from .models import PHASES, WomenSettings

DATA_TYPE = "women_day"
SYMPTOMS = ("headache", "breasts", "bloating", "acne", "mood_swings", "tired", "cravings", "back_pain")
# In the menopause: the complaints of the Menopause Rating Scale (Heinemann
# et al. 2003), in everyday words; sleep problems first (request, 2026-12-05.
MENOPAUSE_SYMPTOMS = (
    "sleep",
    "joints",
    "low_mood",
    "irritable",
    "anxious",
    "exhausted",
    "focus",
    "palpitations",
    "dryness",
    "bladder",
    "libido",
    "headache",
)


def settings(subject_id) -> dict:
    row = WomenSettings.objects.filter(subject_id=subject_id).first()
    if row is None:
        return {"phase": "cycle"}
    try:
        found = notes.decrypt(row.box, subject_id=subject_id, ref=f"women-{subject_id}")
    except Exception:  # noqa: BLE001
        return {"phase": "cycle"}
    for key in ("due", "birth"):
        try:
            found[key] = date.fromisoformat(found[key]) if found.get(key) else None
        except ValueError:
            found[key] = None
    return found


OVERDUE_DAYS = 21  # a due date this long ago: the phase was not changed after the birth
AFTER_BIRTH_DAYS = 84  # twelve weeks: the body recovers, nights belong to the child


def circumstances(subject_id, today: date) -> tuple[str, ...]:
    """For core.circumstances (ADR-0179): pregnant, or in the first twelve weeks after the birth. Only from the
    phase the person chose."""
    from core.circumstances import POSTPARTUM, PREGNANT

    found = settings(subject_id)
    if found.get("phase") == "pregnant":
        due = found.get("due")
        return () if due and (today - due).days > OVERDUE_DAYS else (PREGNANT,)
    if found.get("phase") == "postpartum":
        birth = found.get("birth")
        return () if birth and (today - birth).days > AFTER_BIRTH_DAYS else (POSTPARTUM,)
    return ()


def save_settings(subject_id, phase: str, due: date | None, birth: date | None) -> None:
    row = WomenSettings.objects.filter(subject_id=subject_id).first() or WomenSettings(subject_id=subject_id)
    row.box = notes.encrypt(
        {
            "phase": phase if phase in dict(PHASES) else "cycle",
            "due": due.isoformat() if due else "",
            "birth": birth.isoformat() if birth else "",
        },
        subject_id=subject_id,
        ref=f"women-{subject_id}",
    )
    row.save()


def _records(subject_id):
    return RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type=DATA_TYPE, deleted_at__isnull=True)


def entry(subject_id, day: date) -> dict:
    record = _records(subject_id).filter(source_key=f"women-{day.isoformat()}").first()
    return dict(record.payload) if record else {}


def save_entry(subject_id, day: date, payload: dict) -> None:
    """One entry per day: saving again replaces it (raw records are not
    changed, ADR-0007)."""
    payload = {"day": day.isoformat(), **{k: v for k, v in payload.items() if v not in (None, "", [])}}
    key = f"women-{day.isoformat()}"
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        _records(subject_id).filter(source_key=key).delete()
        if len(payload) == 1:
            return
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


def month_entries(subject_id, first: date, last: date) -> dict:
    return {
        date.fromisoformat(r.payload["day"]): r.payload
        for r in _records(subject_id).filter(
            source_key__gte=f"women-{first.isoformat()}", source_key__lte=f"women-{last.isoformat()}"
        )
    }
