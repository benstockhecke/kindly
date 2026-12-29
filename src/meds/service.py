"""
Medication (ADR-0049): the plan, intake, side effects. Names and doses are
encrypted (core.notes, AAD bound to the person and the medication); the
times live on the medication and in its reminder.
"""

from __future__ import annotations

from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from core import notes
from core.routers import DATABASE
from reminders.service import for_thing, set_for_thing

from . import intake
from .models import EFFECT, MEDICATION, SKIPPED, TAKEN, Medication, MedicationEvent

KIND = "medication"
FIELDS = ("name", "active", "strength", "dose", "reason", "note")  # active ingredient: ADR-0065


def ref(med) -> str:
    return f"med-{med.uid}"


def text(med) -> dict:
    try:
        found = notes.decrypt(med.box, subject_id=med.subject_id, ref=ref(med))
    except Exception:  # noqa: BLE001
        found = {}
    return {f: found.get(f, "") for f in FIELDS} | {"name": found.get("name") or "–"}


def label(med) -> str:
    t = text(med)
    return " ".join(x for x in (t["name"], t["strength"]) if x)


def save(subject_id, med: Medication | None, data: dict) -> Medication:
    med = med or Medication(subject_id=subject_id)
    med.form = data["form"]
    med.kind = data.get("kind", med.kind or "medication")
    med.remind = data.get("remind", True)
    med.as_needed = data["as_needed"]
    med.times = [] if med.as_needed else data["times"]
    assumes = bool(data.get("assume_taken")) and bool(med.times)
    if assumes and not med.assume_taken:
        med.assumed_from = timezone.localdate()  # from now on, never the days before
    med.assume_taken = assumes
    if not assumes:
        med.assumed_from = None
    med.start, med.end = data.get("start"), data.get("end")
    med.box = notes.encrypt({f: (data.get(f) or "")[:300] for f in FIELDS}, subject_id=subject_id, ref=ref(med))
    med.save()
    remind(med, by_email=data.get("by_email"))
    assume(med)
    return med


def remind(med, by_email=None) -> None:
    current = for_thing(med.subject_id, KIND, str(med.uid))
    email = current.by_email if (by_email is None and current) else bool(by_email)
    set_for_thing(
        med.subject_id,
        KIND,
        str(med.uid),
        med.times if med.remind else [],
        by_email=email,
        start=med.start,
        end=med.end,
    )


def delete(med) -> None:
    set_for_thing(med.subject_id, KIND, str(med.uid), [])
    intake.forget(med)
    med.delete()


# Active ingredients that slow the pulse and change the heart rate variability: beta blockers, ivabradine and the two
# calcium antagonists that act on the heart's rhythm (ADR-0179). Matched in the name or the active ingredient the
# person entered; a short list on purpose: only what makes "your pulse says you need rest" wrong.
PULSE_SLOWING = (
    "bisoprolol", "metoprolol", "nebivolol", "carvedilol", "propranolol", "atenolol", "betaxolol", "celiprolol",
    "sotalol", "nadolol", "pindolol", "labetalol", "acebutolol", "ivabradin", "verapamil", "diltiazem",
)  # fmt: skip


def circumstances(subject_id, today: date) -> set[str]:
    """For core.circumstances: a medication of today's plan slows the pulse."""
    from core.circumstances import PULSE_MEDS

    for med in current(subject_id, today):
        if med.kind != MEDICATION or med.as_needed:
            continue
        words = text(med)
        named = f"{words['name']} {words['active']}".lower()
        if any(word in named for word in PULSE_SLOWING):
            return {PULSE_MEDS}
    return set()


def current(subject_id, day: date | None = None):
    day = day or timezone.localdate()
    return [
        m
        for m in Medication.objects.filter(subject_id=subject_id).order_by("kind", "created_at")
        if (m.start is None or m.start <= day) and (m.end is None or day <= m.end)
    ]


def ended(subject_id, day: date | None = None):
    day = day or timezone.localdate()
    return list(Medication.objects.filter(subject_id=subject_id, end__lt=day).order_by("-end"))


def record(
    med, kind: str, day: date, slot: str = "", strength: int | None = None, description: str = "", assumed=False
) -> None:
    """Taken or skipped (replacing an earlier answer for the same time), or a
    side effect."""
    if kind in (TAKEN, SKIPPED) and slot:
        # One row per planned intake, enforced by the database (DA-03): the
        # row is locked and updated, or created; a second request at the
        # same moment waits for the first and then updates its row.
        with transaction.atomic(using=DATABASE):
            MedicationEvent.objects.update_or_create(
                medication=med,
                day=day,
                slot=slot,
                kind__in=(TAKEN, SKIPPED),
                defaults={"kind": kind, "at": timezone.now(), "assumed": assumed},
                create_defaults={"subject_id": med.subject_id, "kind": kind, "at": timezone.now(), "assumed": assumed},
            )
            intake.write(med, kind, day, slot, assumed=assumed)  # under the lock of the answer's row (ADR-0117)
        return
    event = MedicationEvent(
        subject_id=med.subject_id,
        medication=med,
        kind=kind,
        day=day,
        slot=slot,
        at=timezone.now(),
        strength=strength if kind == EFFECT else None,
    )
    if kind == EFFECT:
        event.save()
        event.box = notes.encrypt({"text": description[:500]}, subject_id=med.subject_id, ref=f"medfx-{event.pk}")
        event.save(update_fields=["box"])
        if strength is not None:
            intake.write(med, kind, day, strength=strength, event_pk=event.pk)
    else:
        event.save()


BACK_DAYS = 30  # how far back intake can be entered, taken back or removed (request, 2026-12-14


def assume(med, now=None) -> int:
    """ "Taken unless I say otherwise" (request, 2026-12-15: every planned intake whose time has passed, from
    ``assumed_from`` on and at most BACK_DAYS back, without an answer of the person is entered as taken, marked
    assumed. An answer of the person is never replaced. Returns how many were entered."""
    if not med.assume_taken or med.as_needed or not med.times or med.assumed_from is None:
        return 0
    local = timezone.localtime(now) if now else timezone.localtime()
    today, clock = local.date(), local.strftime("%H:%M")
    first = max(med.assumed_from, med.start or med.assumed_from, today - timedelta(days=BACK_DAYS))
    last = min(today, med.end or today)
    if first > last:
        return 0
    answered = set(
        MedicationEvent.objects.filter(
            medication=med, day__gte=first, day__lte=last, kind__in=(TAKEN, SKIPPED)
        ).values_list("day", "slot")
    )
    entered = 0
    day = first
    while day <= last:
        for slot in med.times:
            if (day, slot) in answered or (day == today and slot > clock):
                continue
            record(med, TAKEN, day, slot, assumed=True)
            entered += 1
        day += timedelta(days=1)
    return entered


def assume_all(subject_id, now=None) -> int:
    return sum(assume(m, now) for m in Medication.objects.filter(subject_id=subject_id, assume_taken=True))


def unrecord(med, day: date, slot: str) -> bool:
    """The answer for one planned intake taken back: open again (request, 2026-12-14: "versehentlich auf genommen
    geklickt")."""
    with transaction.atomic(using=DATABASE):
        gone, _kinds = MedicationEvent.objects.filter(
            medication=med, day=day, slot=slot, kind__in=(TAKEN, SKIPPED)
        ).delete()
        intake.drop(med, day, slot)
    return bool(gone)


def taken_as_needed(subject_id, day: date) -> list[dict]:
    """The intakes when needed of one day, in time order: {"id", "med", "at"}."""
    found = MedicationEvent.objects.filter(subject_id=subject_id, day=day, kind=TAKEN, slot="").select_related(
        "medication"
    )
    return [{"id": e.pk, "med": e.medication, "at": e.at} for e in sorted(found, key=lambda e: e.at)]


def remove_as_needed(med, event_id) -> bool:
    try:
        pk = int(event_id)
    except (TypeError, ValueError):
        return False
    gone, _kinds = MedicationEvent.objects.filter(medication=med, pk=pk, kind=TAKEN, slot="").delete()
    return bool(gone)


def effect_text(event) -> str:
    try:
        return notes.decrypt(event.box, subject_id=event.subject_id, ref=f"medfx-{event.pk}")["text"]
    except Exception:  # noqa: BLE001
        return ""


def day_plan(subject_id, day: date) -> list[dict]:
    """Every planned intake of the day with its state."""
    meds = [m for m in current(subject_id, day) if m.times]
    states = {
        (e.medication_id, e.slot): (e.kind, e.assumed)
        for e in MedicationEvent.objects.filter(
            subject_id=subject_id, day=day, kind__in=(TAKEN, SKIPPED), medication__in=meds
        )
    }
    rows = [
        {
            "med": m,
            "label": label(m),
            "dose": text(m)["dose"],
            "slot": t,
            "state": states.get((m.id, t), ("open", False))[0],
            "assumed": states.get((m.id, t), ("open", False))[1],  # entered by kindly: "forgotten?" is offered
            "assume_taken": m.assume_taken,
        }
        for m in meds
        for t in m.times
    ]
    return sorted(rows, key=lambda r: (r["slot"], r["label"].lower()))


def adherence(med, days: int = 14, today: date | None = None) -> dict | None:
    """Of the planned intakes of the last ``days`` days (today excluded): how
    many were marked taken."""
    if not med.times:
        return None
    today = today or timezone.localdate()
    first = max(
        today - timedelta(days=days),
        med.start or today - timedelta(days=days),
        timezone.localtime(med.created_at).date(),
    )
    planned = max(0, (today - first).days) * len(med.times)
    if planned == 0:
        return None
    taken = (
        MedicationEvent.objects.filter(medication=med, kind=TAKEN, day__gte=first, day__lt=today)
        .exclude(slot="")
        .count()
    )
    return {"taken": min(taken, planned), "planned": planned, "percent": round(100 * min(taken, planned) / planned)}


def overview(subject_id) -> list[dict]:
    """The current medications, then the supplements (ADR-0063), with dose,
    times, intake and recent side effects: for the person, the share view
    and the report."""
    from .models import MedicationPhoto

    found = []
    since = timezone.localdate() - timedelta(days=30)
    photos = dict(MedicationPhoto.objects.filter(subject_id=subject_id).values_list("medication_id", "uid"))
    for m in current(subject_id):
        effects = [
            {"day": e.day, "strength": e.strength, "text": effect_text(e)}
            for e in m.events.filter(kind=EFFECT, day__gte=since).order_by("-day")[:5]
        ]
        found.append(
            {
                "med": m,
                **text(m),
                "label": label(m),
                "times": m.times,
                "as_needed": m.as_needed,
                "supplement": m.kind == "supplement",
                "remind": m.remind,
                "photo": photos.get(m.id),
                "form": m.get_form_display(),
                "adherence": adherence(m),
                "effects": effects,
                "needed_recent": m.events.filter(kind=TAKEN, slot="", day__gte=since).count() if m.as_needed else None,
            }
        )
    return found
