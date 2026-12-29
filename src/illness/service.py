"""
Acute illness (ADR-0164): the phase of being ill, the symptoms of a day, the temperatures measured, the course of a
phase and the hints when to see a doctor. No diagnosis: the person notes what she feels; the hints follow fixed
thresholds of public patient information and say nothing about the cause.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from core.routers import DATABASE
from health.manual import ACCOUNT, SOURCE
from health.mapping import map_pending
from sources.models import RawRecord
from sources.sync import payload_hash

from .mappers import DAY_TYPE, PHASE_TYPE, TESTS, groups, phase_days, symptoms

TEMPERATURE = "loinc:8310-5"
FEVER, HIGH_FEVER = 38.0, 39.5  # °C
FEVER_DAYS, LONG_DAYS = 3, 10
BACK_DAYS = 14  # how far back a phase may start or a day may be noted
AFTER_DAYS = 7  # still recovering after the last day of being ill (as the analyses leave these days out, ADR-0165)
STALE_DAYS = 21  # an open phase nobody looked at for so long is most likely forgotten, not an illness


def _records(subject_id, data_type):
    return RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type=data_type)


def _write(subject_id, data_type: str, key: str, payload: dict | None, day: date) -> None:
    """Raw records are not changed: the record is replaced (ADR-0007); ``None`` removes it."""
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        _records(subject_id, data_type).filter(source_key=key).delete()
        if payload is None:
            return
        record = RawRecord.objects.create(
            subject_id=subject_id,
            source=SOURCE,
            external_account_id=ACCOUNT,
            data_type=data_type,
            source_key=key,
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=timezone.make_aware(datetime.combine(day, time(12, 0))),
            occurred_tz=timezone.get_current_timezone_name(),
            first_seen_at=now,
            last_seen_at=now,
        )
        map_pending(RawRecord.objects.filter(pk=record.pk))


# --- phases ----------------------------------------------------------------------------------------------------


def phases(subject_id) -> list[dict]:
    """All phases, the newest first: {"start", "end" (None while open), "seen"}."""
    found = []
    for record in _records(subject_id, PHASE_TYPE):
        p = record.payload
        try:
            start = date.fromisoformat(p["start"])
        except (KeyError, TypeError, ValueError):
            continue
        end = date.fromisoformat(p["end"]) if p.get("end") else None
        seen = date.fromisoformat(p["seen"]) if p.get("seen") else start
        found.append({"start": start, "end": end, "seen": seen})
    return sorted(found, key=lambda p: p["start"], reverse=True)


def current(subject_id) -> dict | None:
    return next((p for p in phases(subject_id) if p["end"] is None), None)


def phase_of(subject_id, day: date) -> dict | None:
    """The phase the day lies in (an open phase reaches to today)."""
    today = timezone.localdate()
    return next((p for p in phases(subject_id) if p["start"] <= day <= (p["end"] or today)), None)


def _save_phase(subject_id, phase: dict) -> None:
    payload = {
        "start": phase["start"].isoformat(),
        "end": phase["end"].isoformat() if phase["end"] else None,
        "seen": max(phase["seen"], phase["start"]).isoformat(),
    }
    _write(subject_id, PHASE_TYPE, f"illness-phase-{phase['start'].isoformat()}", payload, phase["start"])


def start(subject_id, day: date) -> bool:
    """A new phase from ``day``; not while one is open, nor inside an ended one."""
    today = timezone.localdate()
    if current(subject_id) or not today - timedelta(days=BACK_DAYS) <= day <= today or phase_of(subject_id, day):
        return False
    _save_phase(subject_id, {"start": day, "end": None, "seen": day})
    return True


def end(subject_id, day: date) -> bool:
    """Ends the open phase on ``day`` (the last day of being ill)."""
    found = current(subject_id)
    if not found or not found["start"] <= day <= timezone.localdate():
        return False
    _save_phase(subject_id, {**found, "end": day})
    return True


def reopen(subject_id) -> bool:
    """The last phase goes on (ended too early)."""
    found = phases(subject_id)
    if not found or found[0]["end"] is None:
        return False
    _save_phase(subject_id, {**found[0], "end": None, "seen": max(found[0]["seen"], found[0]["end"])})
    return True


def remove(subject_id, first: date) -> bool:
    """Removes a phase and the days noted in it (entered by mistake)."""
    found = next((p for p in phases(subject_id) if p["start"] == first), None)
    if not found:
        return False
    last = found["end"] or timezone.localdate()
    for record in _records(subject_id, DAY_TYPE):
        day = record.payload.get("day") or ""
        if first.isoformat() <= day <= last.isoformat():
            _write(subject_id, DAY_TYPE, record.source_key, None, first)
    _write(subject_id, PHASE_TYPE, f"illness-phase-{first.isoformat()}", None, first)
    return True


# --- days ------------------------------------------------------------------------------------------------------


# Since 2026-12-13 a day holds entries at times of the day, as many as the person notes (Ben: "nicht pro Tag
# eingeben, sondern flexibel"); the day's values for the analyses stay its strongest per symptom. A day noted before
# is one entry without a time ("day").
OLD_DAY = "day"


def _entries_of(payload: dict) -> list[dict]:
    found = payload.get("entries")
    if isinstance(found, list):
        return [e for e in found if isinstance(e, dict) and e.get("id")]
    if payload.get("symptoms") or payload.get("tests"):
        return [
            {"id": OLD_DAY, "at": "", "symptoms": payload.get("symptoms") or {}, "tests": payload.get("tests") or []}
        ]
    return []


def _store_day(subject_id, day: date, entries: list[dict]) -> None:
    if not entries:
        _write(subject_id, DAY_TYPE, f"illness-{day.isoformat()}", None, day)
        return
    strongest: dict[str, int] = {}
    tests: set[str] = set()
    for entry in entries:
        for key, level in symptoms(entry).items():
            strongest[key] = max(strongest.get(key, 0), level)
        tests |= {t for t in entry.get("tests") or [] if t in TESTS}
    entries = sorted(entries, key=lambda e: e.get("at") or "")
    payload = {"day": day.isoformat(), "symptoms": strongest, "tests": sorted(tests), "entries": entries}
    _write(subject_id, DAY_TYPE, f"illness-{day.isoformat()}", payload, day)


def _day_record(subject_id, day: date):
    return _records(subject_id, DAY_TYPE).filter(source_key=f"illness-{day.isoformat()}").first()


def entry_of(subject_id, entry_id: str) -> dict | None:
    """One entry with its day: {"id", "day", "at", "symptoms", "tests"}; None when there is none."""
    for record in _records(subject_id, DAY_TYPE):
        for entry in _entries_of(record.payload):
            if entry["id"] == entry_id:
                return {**entry, "day": date.fromisoformat(record.payload["day"]), "symptoms": symptoms(entry)}
    return None


def day_entry(subject_id, day: date) -> dict:
    """What a day holds, all its entries together (its strongest per symptom)."""
    record = _day_record(subject_id, day)
    if not record:
        return {"symptoms": {}, "tests": []}
    return {"symptoms": symptoms(record.payload), "tests": [t for t in record.payload.get("tests") or [] if t in TESTS]}


def _phase_for(subject_id, day: date) -> tuple[bool, dict | None]:
    """(possible, the phase the day lies in), started or widened when needed."""
    phase = phase_of(subject_id, day)
    if phase is None:
        open_phase = current(subject_id)
        between = [p for p in phases(subject_id) if p["end"] and day <= p["end"] < (open_phase or {}).get("start", day)]
        if open_phase and day < open_phase["start"] and not between:
            _save_phase(subject_id, {**open_phase, "start": day})  # it began earlier than noted
            _write(subject_id, PHASE_TYPE, f"illness-phase-{open_phase['start'].isoformat()}", None, day)
        elif not start(subject_id, day):
            return False, None
        phase = phase_of(subject_id, day)
    return True, phase


def save_day(subject_id, day: date, found: dict, tests: list[str], at: str = "", entry_id: str = "") -> bool:
    """An entry of symptoms ({symptom: 0-3}) at a time of the day; ``entry_id``: the entry it replaces, also on
    another day. Without a phase on that day one starts there; the open phase is noted as reaching this day."""
    import uuid

    today = timezone.localdate()
    if not today - timedelta(days=BACK_DAYS) <= day <= today:
        return False
    clean = symptoms({"symptoms": found})
    tests = [t for t in tests if t in TESTS]
    if not clean and not tests:
        return False
    possible, phase = _phase_for(subject_id, day)
    if not possible:
        return False
    if entry_id:
        remove_entry(subject_id, entry_id)
    record = _day_record(subject_id, day)
    entries = _entries_of(record.payload) if record else []
    entries.append({"id": entry_id or uuid.uuid4().hex[:12], "at": at, "symptoms": clean, "tests": tests})
    _store_day(subject_id, day, entries)
    if phase and phase["end"] is None and day > phase["seen"]:
        _save_phase(subject_id, {**phase, "seen": day})
    return True


def remove_entry(subject_id, entry_id: str) -> bool:
    """One entry gone; its day keeps the others."""
    for record in _records(subject_id, DAY_TYPE):
        entries = _entries_of(record.payload)
        if any(e["id"] == entry_id for e in entries):
            day = date.fromisoformat(record.payload["day"])
            _store_day(subject_id, day, [e for e in entries if e["id"] != entry_id])
            return True
    return False


def noted(subject_id, first: date, last: date) -> list[dict]:
    """The entries between ``first`` and ``last``, newest first: {"id", "day", "at", "symptoms", "tests"}."""
    found = []
    for record in _records(subject_id, DAY_TYPE):
        try:
            day = date.fromisoformat(record.payload.get("day") or "")
        except ValueError:
            continue
        if first <= day <= last:
            found += [{**e, "day": day, "symptoms": symptoms(e)} for e in _entries_of(record.payload)]
    return sorted(found, key=lambda e: (e["day"], e.get("at") or ""), reverse=True)


def touch(subject_id, day: date) -> None:
    """A temperature measured during the open phase: the phase reaches that day."""
    phase = current(subject_id)
    if phase and day > phase["seen"]:
        _save_phase(subject_id, {**phase, "seen": day})


def entries(subject_id, first: date, last: date) -> dict[date, dict]:
    found = {}
    for record in _records(subject_id, DAY_TYPE):
        try:
            day = date.fromisoformat(record.payload.get("day") or "")
        except ValueError:
            continue
        if first <= day <= last:
            found[day] = {"symptoms": symptoms(record.payload), "tests": record.payload.get("tests") or []}
    return found


def temperatures(subject_id, first: date, last: date) -> list[dict]:
    """Body temperatures measured, in time order: {"day", "at" (aware or None), "value"}."""
    from health.models import Observation

    rows = Observation.objects.filter(
        subject_id=subject_id, concept_id=TEMPERATURE, day__gte=first, day__lte=last
    ).values("day", "start", "value", "raw_record_id", "source")
    return sorted(
        (
            {
                "day": r["day"],
                "at": r["start"],
                "value": r["value"],
                "id": r["raw_record_id"] if r["source"] == SOURCE else None,  # entered by hand: can be changed
            }
            for r in rows
        ),
        key=lambda r: (r["day"], r["at"] or timezone.make_aware(datetime.combine(r["day"], time(0)))),
    )


def course(subject_id, phase: dict) -> list[dict]:
    """Per day of a phase: the groups (strongest symptom each) and the highest temperature."""
    last = phase["end"] or timezone.localdate()
    days = entries(subject_id, phase["start"], last)
    highest: dict[date, float] = {}
    for t in temperatures(subject_id, phase["start"], last):
        highest[t["day"]] = max(highest.get(t["day"], 0), t["value"])
    found = []
    day = phase["start"]
    while day <= last:
        found.append(
            {"day": day, "groups": groups(days.get(day, {}).get("symptoms", {})), "temperature": highest.get(day)}
        )
        day += timedelta(days=1)
    return found


def fever_days(subject_id, first: date, last: date) -> set[date]:
    return {t["day"] for t in temperatures(subject_id, first, last) if t["value"] >= FEVER}


# --- when to see a doctor ----------------------------------------------------------------------------------------


def warnings(subject_id, today: date) -> list[str]:
    """Keys of the hints that apply now: fixed thresholds, no assessment (ADR-0164)."""
    phase = current(subject_id)
    found = []
    recent = temperatures(subject_id, today - timedelta(days=1), today)
    from core import circumstances

    # in pregnancy any fever is a reason to call (ADR-0179): the general thresholds are written for other adults
    if circumstances.PREGNANT in circumstances.of(subject_id, today) and any(t["value"] >= FEVER for t in recent):
        found.append("fever_pregnant")
    elif any(t["value"] >= HIGH_FEVER for t in recent):
        found.append("high_fever")
    fevers = fever_days(subject_id, today - timedelta(days=FEVER_DAYS - 1), today)
    if len(fevers) >= FEVER_DAYS:
        found.append("fever_days")
    latest = entries(subject_id, today - timedelta(days=1), today)
    noted = latest.get(today) or latest.get(today - timedelta(days=1)) or {"symptoms": {}}
    level = noted["symptoms"]
    if level.get("breathless", 0) >= 2 or level.get("chest_pain", 0) >= 2:
        found.append("breathing")
    if level.get("vomiting", 0) >= 2 or level.get("diarrhoea", 0) >= 2:
        found.append("fluids")
    if phase and (today - phase["start"]).days + 1 > LONG_DAYS:
        found.append("long")
    return found


def sick_days(subject_id, first: date, last: date) -> set[date]:
    """The days of all phases between ``first`` and ``last`` (for women's health and the like)."""
    found: set[date] = set()
    for p in phases(subject_id):
        payload = {
            "start": p["start"].isoformat(),
            "end": (p["end"] or max(p["seen"], timezone.localdate())).isoformat(),
        }
        found |= {d for d in phase_days(payload) if first <= d <= last}
    return found


def circumstances(subject_id, today: date) -> tuple[str, ...]:
    """For core.circumstances (ADR-0179): ill while a phase is open, recovering in the days after its end."""
    from core.circumstances import ILL, RECOVERING

    for phase in phases(subject_id):  # the newest first
        if phase["end"] is None:
            if (today - max(phase["seen"], phase["start"])).days <= STALE_DAYS:
                return (ILL,)
        elif 0 <= (today - phase["end"]).days <= AFTER_DAYS:
            return (RECOVERING,)
    return ()
