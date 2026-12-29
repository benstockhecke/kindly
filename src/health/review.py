"""
Kind feedback from the person's own data (ADR-0093): a card of the day, a
weekly review, a note after an entry.

Grounded in what helps people keep going: short, specific feedback about
their own progress (self-efficacy), the good named first and last (the end
of an experience colours its memory), no streaks that can break, no
comparison with others, nothing that blames. Every sentence rests on
numbers: the last seven complete days against the seven before, each with
at least four days of values, and a change large enough to be more than
noise.
"""

from __future__ import annotations

from datetime import date, timedelta

from django.utils import formats, timezone
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

MIN_DAYS = 4


def _n(value: float, decimals: int = 0) -> str:
    return formats.number_format(round(value, decimals), decimals, force_grouping=True)  # 1.631, not 1631


def _minutes(hours: float) -> str:
    minutes = round(abs(hours) * 60)
    return ngettext("%(n)s minute", "%(n)s minutes", minutes) % {"n": minutes}


# code, which way is good (+1 more is good, -1 less is good), smallest change that counts,
# sentence when it went the good way, sentence when it went the other way ({d}: the change, readable)
SIGNALS = (
    (
        "loinc:93832-4",
        +1,
        0.25,
        lambda d: _("This week you slept %(d)s longer on average than the week before.") % {"d": _minutes(d)},
        lambda d: _("This week you slept %(d)s less on average than the week before.") % {"d": _minutes(d)},
    ),
    (
        "loinc:41950-7",
        +1,
        800,
        lambda d: _("You walked %(n)s steps more per day than the week before.") % {"n": _n(d)},
        lambda d: _("You walked %(n)s steps fewer per day than the week before.") % {"n": _n(d)},
    ),
    (
        "loinc:40443-4",
        -1,
        1.5,
        lambda d: (
            _("Your resting heart rate was %(n)s beats lower than the week before: a sign of recovery.") % {"n": _n(d)}
        ),
        lambda d: (
            _(
                "Your resting heart rate was %(n)s beats higher than the week before; that can come from stress, "
                "too little sleep or training, for example."
            )
            % {"n": _n(d)}
        ),
    ),
    (
        "kindly:hrv.night_rmssd",
        +1,
        3,
        lambda d: _("Your night HRV rose by %(n)s ms: your body recovers well.") % {"n": _n(d)},
        lambda d: _("Your night HRV fell by %(n)s ms; your body may need more rest.") % {"n": _n(d)},
    ),
    (
        "kindly:mind.mood",
        +1,
        5,
        lambda d: _("Your mood was %(n)s points better on average than the week before.") % {"n": _n(d)},
        lambda d: _("Your mood was %(n)s points lower than the week before.") % {"n": _n(d)},
    ),
    (
        "kindly:mind.stress_day",
        -1,
        5,
        lambda d: _("You felt %(n)s points less stressed than the week before.") % {"n": _n(d)},
        lambda d: _("You felt %(n)s points more stressed than the week before.") % {"n": _n(d)},
    ),
    (
        "kindly:calendar.busy",
        -1,
        30,
        lambda d: _("Your days were %(d)s less booked than the week before.") % {"d": _minutes(d / 60)},
        lambda d: _("Your days were %(d)s more booked than the week before.") % {"d": _minutes(d / 60)},
    ),
    (
        "kindly:tasks.done",
        +1,
        1,
        lambda d: _("You completed %(n)s more tasks per day than the week before.") % {"n": _n(d, 1)},
        None,
    ),
    (
        "kindly:habits.kept",
        +1,
        0.5,
        lambda d: _("You kept %(n)s more habits per day than the week before.") % {"n": _n(d, 1)},
        None,
    ),
)
CODES = [s[0] for s in SIGNALS]


def _average(days: dict, first: date, last: date) -> float | None:
    found = [v for d, (v, _s) in days.items() if first <= d <= last]
    return sum(found) / len(found) if len(found) >= MIN_DAYS else None


def changes(subject_id, today: date | None = None, daily: dict | None = None) -> list[dict]:
    """The signals that moved: [{"code", "good", "text", "size"}], biggest first."""
    from health.models import catalogue
    from health.views import _daily

    today = today or timezone.localdate()
    if daily is None:  # two weeks are compared: nothing older is read (DA-09)
        concepts = {c: v for c, v in catalogue().items() if c in CODES}
        daily = _daily(subject_id, concepts, CODES, since=today - timedelta(days=15))
    end = today - timedelta(days=1)  # complete days only: today's steps are still growing
    found = []
    for code, way, smallest, good, bad in SIGNALS:
        days = daily.get(code) or {}
        now = _average(days, end - timedelta(days=6), end)
        before = _average(days, end - timedelta(days=13), end - timedelta(days=7))
        if now is None or before is None or abs(now - before) < smallest:
            continue
        better = (now - before) * way > 0
        if not better and bad is None:
            continue
        found.append(
            {
                "code": code,
                "good": better,
                "text": (good if better else bad)(abs(now - before)),
                "size": abs(now - before) / smallest,
            }
        )
    return sorted(found, key=lambda f: -f["size"])


def day_card(subject_id, today: date | None = None, found: list | None = None) -> str | None:
    """One kind sentence for today, a different one each day; nothing when nothing is true."""
    today = today or timezone.localdate()
    good = [f for f in (found if found is not None else changes(subject_id, today)) if f["good"]]
    if good:
        return good[today.toordinal() % len(good)]["text"]
    return None  # no count of days instead (ADR-0110: counting messages are gone)


def week(subject_id, today: date | None = None, found: list | None = None) -> dict:
    """The weekly review: one thing to watch, then up to three that went well (the good comes last)."""
    today = today or timezone.localdate()
    found = found if found is not None else changes(subject_id, today)
    end = today - timedelta(days=1)
    return {
        "watch": [f for f in found if not f["good"]][:1],
        "good": [f for f in found if f["good"]][:3],
        "first": end - timedelta(days=6),
        "last": end,
    }
