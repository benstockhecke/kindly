"""
Early warning signs from one's own data (ADR-0054). Relapses of depression
and crises often announce themselves: shorter sleep, falling mood, rising
tension, a questionnaire clearly worse. kindly compares the last days with
the person's own four weeks before and, when two signs come together (or
one is strong), says so, to the person only, with their own warning signs
from the crisis plan. Nobody else is told; it is no diagnosis.
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import mean

from django.utils.translation import gettext as _

from health.models import Observation
from health.series import per_day

SLEEP, MOOD, TENSION_MAX = "loinc:93832-4", "kindly:mind.mood", "kindly:mind.tension_max"
RECENT, BASE = 3, 28


def _series(subject_id, code, start: date, end: date) -> dict:
    rows = list(
        Observation.objects.filter(subject_id=subject_id, concept_id=code, day__gte=start, day__lte=end).values(
            "concept_id", "day", "value", "source", "provenance"
        )
    )
    if code == MOOD:  # several moments a day: their mean
        days: dict = {}
        for r in rows:
            days.setdefault(r["day"], []).append(r["value"])
        return {d: mean(v) for d, v in days.items()}
    return {d: v for d, (v, _s) in per_day(rows).get(code, {}).items()}


def signs(subject_id, today: date) -> list[str]:
    recent_start = today - timedelta(days=RECENT - 1)
    base_start, base_end = recent_start - timedelta(days=BASE), recent_start - timedelta(days=1)
    found = []
    sleep = _series(subject_id, SLEEP, base_start, today)
    recent = [v for d, v in sleep.items() if d >= recent_start]
    base = [v for d, v in sleep.items() if d <= base_end]
    if len(recent) >= 2 and len(base) >= 10 and mean(recent) <= mean(base) - 1:  # hours
        found.append(
            _("You have slept clearly shorter than usual for a few nights (about %(h)s hours less).")
            % {"h": round(mean(base) - mean(recent), 1)}
        )
    mood = _series(subject_id, MOOD, base_start, today)
    recent = [v for d, v in mood.items() if d >= recent_start]
    base = [v for d, v in mood.items() if d <= base_end]
    if len(recent) >= 2 and len(base) >= 7 and mean(recent) <= mean(base) - 15:
        found.append(_("Your mood has been clearly lower than in the weeks before."))
    tension = _series(subject_id, TENSION_MAX, today - timedelta(days=3), today)
    if sum(1 for v in tension.values() if v >= 70) >= 3:
        found.append(_("Your tension was very high on several days."))
    try:
        from questionnaires.service import history

        latest = history(subject_id, "phq9", limit=1)
        if latest and latest[0]["clear"] and latest[0]["change"] > 0 and (today - latest[0]["day"]).days <= 14:
            found.append(_("Your last PHQ-9 was clearly higher than the one before."))
    except Exception:  # noqa: BLE001 - a hint must never break a page
        pass
    return found if len(found) >= 2 or any("PHQ-9" in s for s in found) else []
