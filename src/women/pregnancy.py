"""
Pregnancy and the weeks after (ADR-0053): the week of pregnancy from the
due date, and the usual appointments of prenatal care in Germany
(Mutterschafts-Richtlinien) as orientation, to take into the calendar.
"""

from __future__ import annotations

from datetime import date, timedelta

from django.utils.translation import gettext_lazy as _

DAYS = 280  # from the first day of the last period to the due date

# (first week, last week, what)
MILESTONES = [
    (9, 12, _("First ultrasound screening")),
    (19, 22, _("Second ultrasound screening")),
    (24, 28, _("Glucose tolerance test (gestational diabetes)")),
    (29, 32, _("Third ultrasound screening")),
    (36, 37, _("Choose and register at the birth clinic, if not done")),
]


def week(due: date, today: date) -> dict:
    """ "SSW 23+4": completed weeks and days since the first day of the last
    period, the trimester, the days left."""
    start = due - timedelta(days=DAYS)
    days = (today - start).days
    weeks, rest = divmod(max(0, days), 7)
    return {
        "weeks": weeks,
        "days": rest,
        "trimester": 1 if weeks < 13 else (2 if weeks < 27 else 3),
        "left": (due - today).days,
        "start": start,
    }


def checkups(due: date, today: date) -> list[dict]:
    """Prenatal checkups: every four weeks until week 32, then every two."""
    start = due - timedelta(days=DAYS)
    found = []
    for first, last, label in MILESTONES:
        begin, end = start + timedelta(weeks=first), start + timedelta(weeks=last, days=6)
        found.append(
            {
                "label": label,
                "from": begin,
                "to": end,
                "first": first,
                "last": last,
                "now": begin <= today <= end,
                "past": end < today,
            }
        )
    return found


def checkup_rhythm(weeks: int) -> str:
    return str(_("Prenatal checkup every four weeks")) if weeks < 32 else str(_("Prenatal checkup every two weeks"))


def after_birth(birth: date, today: date) -> dict:
    days = (today - birth).days
    return {"weeks": days // 7, "days": days % 7, "childbed": days <= 56}
