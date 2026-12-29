"""
Headache diary (Zielgruppen Z3, ADR-0125): the entries of a day, the months at a glance, the report part, and,
only behind the operator switch KINDLY_HEADACHE_TRIGGER_HINTS, descriptive hints about what was different before
attacks. Never a forecast of attacks.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from statistics import mean, pstdev

from django.db import transaction
from django.utils import timezone

from core.routers import DATABASE
from health.manual import ACCOUNT, SOURCE
from health.mapping import map_pending
from sources.models import RawRecord
from sources.sync import payload_hash

from .mappers import ACUTE, ATTACKS, DATA_TYPE, EFFECTS, KINDS, MAX_ATTACKS, STRENGTH, SYMPTOMS, attacks

SLEEP, STRESS, BLEEDING, PRESSURE_CHANGE = (
    "loinc:93832-4",
    "kindly:mind.stress_day",
    "kindly:women.bleeding",
    "kindly:weather.pressure_change",
)
MIN_ATTACK_DAYS, MIN_OTHER_DAYS = 5, 10


def _records(subject_id):
    return RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type=DATA_TYPE)


def day_entry(subject_id, day: date) -> list[dict]:
    record = _records(subject_id).filter(source_key=f"headache-{day.isoformat()}").first()
    return attacks(record.payload) if record else []


def is_free(subject_id, day: date) -> bool:
    """The day was noted as free of headache (an explicit zero, ADR-0165)."""
    record = _records(subject_id).filter(source_key=f"headache-{day.isoformat()}").first()
    return bool(record and record.payload.get("free") and not attacks(record.payload))


def mark_free(subject_id, day: date, free: bool = True) -> bool:
    """Notes the day as free of headache, or takes that back; not on a day with attacks."""
    if day_entry(subject_id, day):
        return False
    _save(subject_id, day, [], free=free)
    return True


def _save(subject_id, day: date, found: list[dict], free: bool = False) -> None:
    key = f"headache-{day.isoformat()}"
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        _records(subject_id).filter(source_key=key).delete()
        if not found and not free:
            return
        payload = {"day": day.isoformat(), "attacks": found, **({"free": True} if free and not found else {})}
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


def add_attack(subject_id, day: date, attack: dict) -> bool:
    """One more attack on the day (raw records are not changed: the day's record is replaced, ADR-0007). A
    medication from the person's list is noted as taken there too."""
    found = day_entry(subject_id, day)
    if len(found) >= MAX_ATTACKS:
        return False
    clean = {
        "start": attack.get("start") or "",
        "hours": attack.get("hours"),
        "strength": attack.get("strength"),
        "kind": attack.get("kind") if attack.get("kind") in KINDS else "unsure",
        "symptoms": [s for s in attack.get("symptoms") or [] if s in SYMPTOMS],
        "med": attack.get("med") or "",
        "effect": attack.get("effect") if attack.get("effect") in EFFECTS else None,
    }
    if not attacks({"attacks": [clean]}):
        return False
    _save(subject_id, day, [*found, clean])
    if clean["med"] and clean["med"] != "other":
        from meds.models import TAKEN, Medication
        from meds.service import record

        med = Medication.objects.filter(subject_id=subject_id, uid=clean["med"], as_needed=True).first()
        if med is not None:
            record(med, TAKEN, day)
    return True


def remove_attack(subject_id, day: date, index: int) -> None:
    found = day_entry(subject_id, day)
    if 0 <= index < len(found):
        del found[index]
        _save(subject_id, day, found)


def _daily(subject_id, code, start, end) -> dict:
    from goals.service import daily

    return daily(subject_id, code, start, end)


def months(subject_id, today: date, count: int = 6) -> list[dict]:
    """Per calendar month: attacks, days with headache, days with acute medication (plainly, as doctors ask)."""
    first = (today.replace(day=1) - timedelta(days=31 * (count - 1))).replace(day=1)
    per_day = {d: v for d, v in _daily(subject_id, ATTACKS, first, today).items() if v > 0}  # not the free days
    strength = _daily(subject_id, STRENGTH, first, today)
    acute = _daily(subject_id, ACUTE, first, today)
    found = []
    month = first
    while month <= today:
        nxt = (month + timedelta(days=32)).replace(day=1)
        days = [d for d in per_day if month <= d < nxt]
        found.append(
            {
                "month": month,
                "attacks": int(sum(per_day[d] for d in days)),
                "days": len(days),
                "acute_days": sum(1 for d in acute if month <= d < nxt and acute[d] >= 1),
                "strength": round(mean(strength[d] for d in days), 1) if days else None,
            }
        )
        month = nxt
    return list(reversed(found))


def recent(subject_id, today: date, days: int = 14) -> list[dict]:
    from meds.models import Medication
    from meds.service import label

    names = {str(m.uid): label(m) for m in Medication.objects.filter(subject_id=subject_id, as_needed=True)}
    found = []
    for i in range(days):
        day = today - timedelta(days=i)
        for n, a in enumerate(day_entry(subject_id, day)):
            found.append(
                {
                    "day": day,
                    "index": n,
                    **a,
                    "kind_label": KINDS.get(a.get("kind"), ""),
                    "symptom_labels": [SYMPTOMS[s] for s in a.get("symptoms") or [] if s in SYMPTOMS],
                    "med_label": names.get(a.get("med"), "") if a.get("med") != "other" else "",
                    "effect_label": EFFECTS.get(a.get("effect"), ""),
                }
            )
    return found


def report_part(subject_id, start: date, end: date) -> dict | None:
    """For the report for neurology: the months of the period and the attacks."""
    per_day = {d: v for d, v in _daily(subject_id, ATTACKS, start, end).items() if v > 0}
    if not per_day:
        return None
    acute = _daily(subject_id, ACUTE, start, end)
    strength = _daily(subject_id, STRENGTH, start, end)
    return {
        "months": [
            m
            for m in months(subject_id, end, count=max(1, (end - start).days // 30 + 1))
            if m["month"] <= end and m["month"] >= start.replace(day=1)
        ],
        "attacks": int(sum(per_day.values())),
        "days": len(per_day),
        "acute_days": sum(1 for v in acute.values() if v >= 1),
        "strength": round(mean(strength.values()), 1) if strength else None,
    }


def hints(subject_id, today: date, days: int = 180) -> list[dict]:
    """Behind KINDLY_HEADACHE_TRIGGER_HINTS (off by default): what was different on the day before attacks than on
    other days, in the person's own data. Descriptive only: no cause, no forecast. Empty when the switch is off or
    there are too few days."""
    from core.medical import allowed

    if not allowed("headache_triggers", subject_id):  # a medical part (ADR-0145)
        return []
    start = today - timedelta(days=days)
    attack_days = {d for d, v in _daily(subject_id, ATTACKS, start, today).items() if v > 0}
    if len(attack_days) < MIN_ATTACK_DAYS:
        return []
    found = []
    # (code, offset: the day looked at relative to the attack's day, label, wording when higher, when lower)
    for code, offset, key in (
        (SLEEP, 0, "sleep"),
        (STRESS, -1, "stress"),
        (PRESSURE_CHANGE, 0, "pressure"),
        (BLEEDING, 0, "bleeding"),
    ):
        values = _daily(subject_id, code, start - timedelta(days=2), today)
        before = [values[d + timedelta(days=offset)] for d in attack_days if d + timedelta(days=offset) in values]
        others = [v for d, v in values.items() if d - timedelta(days=offset) not in attack_days]
        if len(before) < MIN_ATTACK_DAYS or len(others) < MIN_OTHER_DAYS:
            continue
        spread = pstdev(others) or 0
        difference = mean(before) - mean(others)
        if spread and abs(difference) >= 0.5 * spread:
            found.append(
                {"key": key, "higher": difference > 0, "before": mean(before), "others": mean(others), "n": len(before)}
            )
    return found
