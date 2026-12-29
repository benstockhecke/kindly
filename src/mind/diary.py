"""
The diary (ADR-0041): moments (any time, several a day) and the look back
on a day (once per day; saving again replaces it). Each entry is a raw
record of its topic; free text goes into a separate, encrypted note record
without an area, so sharing "wellbeing" never shares notes.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta

from django.db import transaction
from django.utils import timezone

from core import notes
from core.routers import DATABASE
from health.manual import ACCOUNT, DIARY_NOTE, SOURCE
from health.mapping import map_pending
from sources.models import RawRecord
from sources.sync import payload_hash

from .topics import CONTEXT, DAY, EMOTION_KEYS, MAXIMUM, MOMENT, QUESTIONS, TOPICS, URGES

ORIGIN = "topic:{}"  # who asked: a topic; later "assistant:<model>"


def _answer(question, value) -> dict:
    return {
        "q": question.key,
        "v": question.version,
        "text": str(question.text),
        "origin": ORIGIN.format(question.key.split(".")[0]),
        "value": value,
    }


def _record(subject_id, data_type: str, key: str, payload: dict, moment: datetime) -> RawRecord:
    now = timezone.now()
    return RawRecord.objects.create(
        subject_id=subject_id,
        source=SOURCE,
        external_account_id=ACCOUNT,
        data_type=data_type,
        source_key=key,
        payload=payload,
        payload_sha256=payload_hash(payload),
        occurred_at=timezone.make_aware(moment, timezone.get_current_timezone())
        if timezone.is_naive(moment)
        else moment,
        occurred_tz=timezone.get_current_timezone_name(),
        first_seen_at=now,
        last_seen_at=now,
    )


def save(
    subject_id,
    *,
    kind: str,
    moment: datetime,
    ratings: dict,
    texts: dict,
    note: str = "",
    emotions=(),
    context=(),
    day: date | None = None,
    skills=(),
    helped: int | None = None,
) -> RawRecord | None:
    """Store one entry. ``ratings``: {question key: value in the question's
    range}; ``texts``: {question key: text}; ``note``: free text; ``skills``:
    keys of skills used, ``helped``: 0 no, 1 somewhat, 2 clearly. Returns
    None when nothing was entered.

    One record per topic (and one for the sensitive answers, which form an
    area of their own); text goes into one encrypted note record."""
    ratings = {
        k: int(v)
        for k, v in ratings.items()
        if k in QUESTIONS and v is not None and 0 <= int(v) <= MAXIMUM.get(QUESTIONS[k].kind, 100)
    }
    texts = {k: v.strip() for k, v in texts.items() if k in QUESTIONS and (v or "").strip()}
    note = (note or "").strip()
    emotions = sorted(set(emotions) & EMOTION_KEYS)
    context = sorted(set(context) & set(CONTEXT))
    skills = sorted({str(s)[:40] for s in skills if s})
    helped = helped if helped in (0, 1, 2) else None
    if not (ratings or texts or note or emotions or context or skills or helped is not None):
        return None
    tz = timezone.get_current_timezone_name()
    key = f"day-{day.isoformat()}" if kind == DAY else f"moment-{uuid.uuid4()}"
    with transaction.atomic(using=DATABASE):
        if kind == DAY:
            delete(subject_id, key)  # one look back per day: saving again replaces it
        note_ref = ""
        if texts or note:
            note_ref = f"note-{key}"
            box = notes.encrypt(
                {"answers": [_answer(QUESTIONS[k], v) for k, v in texts.items()], "note": note},
                subject_id=subject_id,
                ref=note_ref,
            )
            _record(subject_id, DIARY_NOTE, note_ref, {"entry": key, **box}, moment)
        groups = defaultdict(dict)  # (topic, data type) -> answers
        for k, v in ratings.items():
            topic = k.split(".")[0]
            groups[(topic, URGES if QUESTIONS[k].sensitive else TOPICS[topic].data_type)][k] = v
        if skills or helped is not None:
            groups.setdefault(("tension", TOPICS["tension"].data_type), {})
        if not any(t == "general" for t, _dt in groups):
            groups.setdefault(("general", TOPICS["general"].data_type), {})
        record = None
        for (topic, data_type), answers in sorted(groups.items()):
            payload = {
                "kind": kind,
                "at": moment.isoformat(timespec="minutes"),
                "tz": tz,
                "topic": topic,
                "answers": [_answer(QUESTIONS[k], v) for k, v in answers.items()],
                "emotions": [],
                "context": [],
                "note": "",
            }
            if topic == "general":
                payload.update(emotions=emotions, context=context, note=note_ref)
            if topic == "tension" and data_type != URGES:
                payload.update(skills=skills, helped=helped)
            if kind == DAY:
                payload["day"] = day.isoformat()
            suffix = "" if topic == "general" else ("-urges" if data_type == URGES else f"-{topic}")
            created = _record(subject_id, data_type, key + suffix, payload, moment)
            record = created if topic == "general" else (record or created)
        map_pending(RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, source_key__startswith=key))
    return record


def _entries(subject_id):
    types = [t.data_type for t in TOPICS.values() if t.key != "activation"] + [URGES]
    return RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type__in=types, deleted_at__isnull=True)


def delete(subject_id, key: str) -> bool:
    """An entry with its note; its values go with it (database cascade)."""
    found = RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, source_key__in=[key, f"note-{key}"])
    found |= RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, source_key__startswith=f"{key}-")
    count = found.count()
    found.delete()
    return bool(count)


def read_note(record: RawRecord) -> dict:
    try:
        return notes.decrypt(record.payload, subject_id=record.subject_id, ref=record.source_key)
    except Exception:  # noqa: BLE001 - a note that cannot be read is shown as such, never breaks the page
        return {"unreadable": True}


def recent(subject_id, since: date, until: date | None = None) -> list[dict]:
    """Entries since ``since`` (and up to ``until``), newest first, with their
    notes decrypted; the records of one entry (one per topic) shown together."""
    found_records = _entries(subject_id).filter(occurred_at__date__gte=since - timedelta(days=1))
    if until is not None:
        found_records = found_records.filter(occurred_at__date__lte=until + timedelta(days=1))
    records = list(found_records.order_by("-occurred_at", "source_key"))
    keys = [r.payload.get("note") for r in records if r.payload.get("note")]
    note_records = {
        r.source_key: r
        for r in RawRecord.objects.filter(
            subject_id=subject_id, source=SOURCE, data_type=DIARY_NOTE, source_key__in=keys
        )
    }
    found, by_key = [], {}
    for record in records:
        p = record.payload
        base = record.source_key
        for suffix in ("-urges", *(f"-{t}" for t in TOPICS if t != "general")):  # one entry, one record per topic
            base = base.removesuffix(suffix)
        entry = by_key.get(base)
        if entry is None:
            entry = {
                "record": record,
                "key": base,
                "kind": p.get("kind"),
                "day": p.get("day") or timezone.localtime(record.occurred_at).date().isoformat(),
                "answers": [],
                "emotions": [],
                "context": [],
                "skills": [],
                "helped": None,
                "note": None,
            }
            by_key[base] = entry
            found.append(entry)
        entry["answers"] += p.get("answers") or []
        entry["emotions"] += p.get("emotions") or []
        entry["context"] += p.get("context") or []
        entry["skills"] += p.get("skills") or []
        if p.get("helped") is not None:
            entry["helped"] = p["helped"]
        note = note_records.get(p.get("note"))
        if note:
            entry["note"] = read_note(note)
    return [e for e in found if since.isoformat() <= e["day"] <= (until or date.max).isoformat()]


def on_day(subject_id, day: date) -> list[dict]:
    """The entries of one day, the look back first, then the moments in the
    order of the day."""
    found = recent(subject_id, day, day)
    return sorted(found, key=lambda e: (e["kind"] != DAY, e["record"].occurred_at))


def day_review(subject_id, day: date) -> dict | None:
    key = f"day-{day.isoformat()}"
    records = list(_entries(subject_id).filter(source_key__startswith=key))
    if not records:
        return None
    note = RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, source_key=f"note-{key}").first()
    found = {"ratings": {}, "note": read_note(note) if note else {}, "skills": [], "helped": None}
    for record in records:
        found["ratings"].update({a["q"]: a.get("value") for a in record.payload.get("answers") or []})
        found["skills"] += record.payload.get("skills") or []
        if record.payload.get("helped") is not None:
            found["helped"] = record.payload["helped"]
    return found


def notes_for_export(subject_id) -> list[dict]:
    """All notes in plain text for the person's own export (data portability)."""
    found = []
    for record in RawRecord.objects.filter(
        subject_id=subject_id, source=SOURCE, data_type=DIARY_NOTE, deleted_at__isnull=True
    ).order_by("occurred_at"):
        found.append({"entry": record.payload.get("entry"), "at": record.occurred_at, **read_note(record)})
    return found


__all__ = ["DAY", "MOMENT", "save", "delete", "recent", "day_review", "notes_for_export"]
