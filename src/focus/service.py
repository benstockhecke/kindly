"""
Everyday life and focus (Zielgruppen Z6, ADR-0128). The day from calendar and tasks; medication times next to
sleep, resting heart rate and mood. Only behind KINDLY_MED_EFFECT_VIEWS (off): days with and without a medication
side by side, because that comes close to assessing a therapy.
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import mean

from django.utils import timezone

SLEEP, RESTING, MOOD = "loinc:93832-4", "loinc:40443-4", "kindly:mind.mood"
TASKS = ("kindly:tasks.open", "kindly:tasks.overdue", "kindly:tasks.done")
MIN_DAYS = 5


def _daily(subject_id, code, start, end) -> dict:
    from goals.service import daily

    return daily(subject_id, code, start, end)


def today(subject_id, day: date) -> dict:
    """Appointments (own and from connected calendars), task numbers and the medications of the day."""
    from planner.external import appointments, per_day
    from planner.today import entries_on

    items = [
        {"time": e["start"], "end": e["end"], "title": e["title"], "kind": "plan"} for e in entries_on(subject_id, day)
    ]
    for a in per_day(appointments(subject_id, day, day), day, day).get(day, []):
        timed = not a["all_day"] and a["start"].date() == day
        items.append(
            {
                "time": a["start"].time() if timed else None,
                "end": a["end"].time() if timed else None,
                "title": a["title"],
                "kind": "calendar",
                "source": a["source_label"],
            }
        )
    items.sort(key=lambda i: (i["time"] is not None, i["time"] or timezone.datetime.min.time()))
    tasks = {}
    for code in TASKS:
        found = _daily(subject_id, code, day - timedelta(days=2), day)
        if found:
            tasks[code.split(".")[-1]] = int(found[max(found)])
    return {"items": items, "tasks": tasks, "meds": medications_today(subject_id, day)}


def medications_today(subject_id, day: date) -> list[dict]:
    from meds.models import SKIPPED, TAKEN, Medication, MedicationEvent
    from meds.service import label

    found = []
    for med in Medication.objects.filter(subject_id=subject_id, end__isnull=True).order_by("id"):
        events = {e.slot: e for e in MedicationEvent.objects.filter(medication=med, day=day, kind__in=(TAKEN, SKIPPED))}
        if med.as_needed:
            taken = [
                timezone.localtime(e.at).strftime("%H:%M")
                for e in MedicationEvent.objects.filter(medication=med, day=day, kind=TAKEN, slot="")
            ]
            found.append({"uid": med.uid, "label": label(med), "as_needed": True, "taken": taken})
        else:
            found.append(
                {
                    "uid": med.uid,
                    "label": label(med),
                    "as_needed": False,
                    "slots": [
                        {
                            "time": t,
                            "state": events[t].kind if t in events else "",
                            "at": timezone.localtime(events[t].at).strftime("%H:%M") if t in events else "",
                        }
                        for t in med.times
                    ],
                }
            )
    return found


def course(subject_id, end: date, days: int = 14) -> list[dict]:
    """Per day: when each medication was taken, the night's sleep, resting heart rate, mood. No rating."""
    from meds.models import TAKEN, MedicationEvent
    from meds.service import label

    start = end - timedelta(days=days - 1)
    sleep, resting, mood = (_daily(subject_id, c, start, end) for c in (SLEEP, RESTING, MOOD))
    intakes = {}
    for e in MedicationEvent.objects.filter(
        subject_id=subject_id, kind=TAKEN, day__gte=start, day__lte=end
    ).select_related("medication"):
        intakes.setdefault(e.day, []).append(f"{label(e.medication)} {timezone.localtime(e.at).strftime('%H:%M')}")
    return [
        {
            "day": d,
            "intakes": sorted(intakes.get(d, [])),
            "sleep": sleep.get(d),
            "resting": resting.get(d),
            "mood": mood.get(d),
        }
        for d in (end - timedelta(days=i) for i in range(days))
    ]


def with_and_without(subject_id, end: date, days: int = 60) -> list[dict]:
    """Behind KINDLY_MED_EFFECT_VIEWS (off): per medication, the days with an intake against the days without, for
    sleep, resting heart rate and mood. Empty when the switch is off or there are too few days of either."""
    from core.medical import allowed

    if not allowed("med_effects", subject_id):  # a medical part (ADR-0145)
        return []
    from meds.models import TAKEN, Medication, MedicationEvent
    from meds.service import label

    start = end - timedelta(days=days - 1)
    values = {c: _daily(subject_id, c, start, end) for c in (SLEEP, RESTING, MOOD)}
    found = []
    for med in Medication.objects.filter(subject_id=subject_id):
        taken = set(
            MedicationEvent.objects.filter(medication=med, kind=TAKEN, day__gte=start, day__lte=end).values_list(
                "day", flat=True
            )
        )
        rows = []
        for code, series in values.items():
            on = [v for d, v in series.items() if d in taken]
            off = [v for d, v in series.items() if d not in taken]
            if len(on) >= MIN_DAYS and len(off) >= MIN_DAYS:
                rows.append(
                    {"code": code, "with": mean(on), "without": mean(off), "n_with": len(on), "n_without": len(off)}
                )
        if rows:
            found.append({"label": label(med), "rows": rows})
    return found


def report_part(subject_id, start: date, end: date) -> dict | None:
    rows = [r for r in course(subject_id, end, (end - start).days + 1) if r["intakes"]]
    return {"rows": rows[:31]} if rows else None
