"""
Stage C of training (Zielgruppen section 4.1, ADR-0135), behind KINDLY_TRAINING_ADAPT (off): kindly adapts the
amount of a professional's training plan week by week, within the bounds the professional set.

This is software that steers a therapy (also for people with depression): a medical device under the MDR. It is
built so that Ben can see what would be possible; it must never be switched on in production without a conformity
assessment. What keeps it narrow:

* only plans where someone chose "kindly may adapt the amount", with a lowest and highest level in percent of the
  plan as written: a professional when suggesting it (accepting the plan is the person's consent), or the person
  for their own plan (ADR-0136). The person can stop it on any plan and start it again; on a professional's plan
  only within the professional's bounds, never on one the professional did not allow;
* one step a week at most (up 5 %, down 10 %), from the week before: sessions done against planned, effort (0-10)
  and mood after the sessions (Z5), the person's own "How do you feel today?" (Z4);
* the person's own say comes first: "keep last week's amount" overrides the step;
* any sign of self-harm thoughts in a questionnaire of the last 14 days stops the adapting, the plan stays as it
  was, and the way leads to crisis help instead of training;
* the professional sees every week's level and its reasons on their page; kindly never changes the exercises, the
  days or the plan itself, only reps and weight.
"""

from __future__ import annotations

from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core import medical
from core.routers import DATABASE

UP, DOWN = 5, 10  # percent per week
LOWEST, HIGHEST = 50, 150  # the widest bounds a professional can set
SAFETY_DAYS = 14
REASONS = {
    "start": _("first week of the plan: as written"),
    "few": _("fewer than half of the planned sessions done"),
    "hard": _("sessions felt very hard (effort 8 or more)"),
    "mood": _("mood after the sessions mostly worse"),
    "tired": _("you mostly felt tired or exhausted"),
    "steady": _("sessions done, effort moderate, mood the same or better"),
    "same": _("no clear direction: same amount"),
    "bound": _("at the bound your professional set"),
    "kept": _("you chose to keep last week's amount"),
    "ill": _("you were ill: the week does not count, same amount"),
    "safety": _("paused: a questionnaire noted thoughts of self-harm"),
}


DEFAULT_LOW, DEFAULT_HIGH = 80, 120


def enabled(task) -> bool:
    found = (task.spec or {}).get("adapt")
    return bool(
        medical.allowed("training_adapt", task.subject_id)
        and task.kind == "training"
        and found
        and not found.get("off")
    )


def switch(task) -> str | None:
    """What the person can do on an active training plan: "off" (stop it), "on" (start it) or nothing.
    Their own plans they may start; a professional's plan only if the professional allowed it."""
    if not medical.allowed("training_adapt", task.subject_id) or task.kind != "training" or task.status != "active":
        return None
    found = (task.spec or {}).get("adapt")
    if found:
        return "on" if found.get("off") else "off"
    return "on" if task.origin != "professional" else None


def set_on(task, on: bool, post=None) -> None:
    """The person starts or stops the adapting (ADR-0136). Stopping keeps the weeks so far; the plan as written
    applies again. Starting their own plan takes their bounds; a professional's plan keeps the professional's."""
    wanted = switch(task)
    if wanted is None or (wanted == "on") != on:
        return
    from .models import Task

    with transaction.atomic(using=DATABASE):
        locked = Task.objects.select_for_update().get(pk=task.pk)
        spec = dict(locked.spec or {})
        found = dict(spec.get("adapt") or {})
        if not on:
            found["off"] = True
        elif found:
            found.pop("off", None)
        else:
            found = read_bounds({"adapt": "on", **{k: (post or {}).get(k) for k in ("adapt_low", "adapt_high")}}) or {
                "low": DEFAULT_LOW,
                "high": DEFAULT_HIGH,
                "weeks": {},
            }
        if on:  # a fresh start: this week as written, steps from the next week on
            found["weeks"] = {
                **(found.get("weeks") or {}),
                week_key(timezone.localdate()): {"level": 100, "why": ["start"]},
            }
        spec["adapt"] = found
        locked.spec = spec
        locked.save(update_fields=["spec"])
        task.spec = locked.spec


def read_bounds(post) -> dict | None:
    """The choice on the training form (the professional's or the person's own): {"low", "high"} or None."""
    if not medical.is_on("training_adapt") or post.get("adapt") != "on":
        return None
    try:
        low, high = int(post.get("adapt_low") or DEFAULT_LOW), int(post.get("adapt_high") or DEFAULT_HIGH)
    except ValueError:
        return None
    low, high = max(LOWEST, min(100, low)), min(HIGHEST, max(100, high))
    return {"low": low, "high": high, "weeks": {}}


def week_key(day: date) -> str:
    year, week, _weekday = day.isocalendar()
    return f"{year}-W{week:02d}"


def _monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _safety(subject_id, today: date) -> bool:
    from health.models import Observation
    from questionnaires.instruments import SAFETY_CONCEPT

    return Observation.objects.filter(
        subject_id=subject_id, concept_id=SAFETY_CONCEPT, value__gt=0, day__gte=today - timedelta(days=SAFETY_DAYS)
    ).exists()


def _feel(subject_id, start: date, end: date) -> float | None:
    from health.models import Observation
    from health.readiness import FEEL

    values = [
        float(v)
        for v in Observation.objects.filter(
            subject_id=subject_id, concept_id=FEEL, day__gte=start, day__lt=end
        ).values_list("value", flat=True)
    ]
    return sum(values) / len(values) if values else None


def _mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def decide(task, today: date, previous: int) -> tuple[int, list[str]]:
    """This week's level from the week before: (level in percent, reasons)."""
    bounds = task.spec["adapt"]
    monday = _monday(today)
    start = max(task.start, monday - timedelta(days=7))
    planned = [
        start + timedelta(days=i)
        for i in range((monday - start).days)
        if not task.weekdays or (start + timedelta(days=i)).weekday() in task.weekdays
    ]
    if not planned:
        return previous, ["start"]
    done = [d for d in task.done_days if start.isoformat() <= d < monday.isoformat()]
    feedback = [f for d, f in (task.feedback or {}).items() if start.isoformat() <= d < monday.isoformat()]
    effort, mood = _mean(f.get("effort") for f in feedback), _mean(f.get("mood") for f in feedback)
    feel = _feel(task.subject_id, start, monday)
    share = len(done) / len(planned)
    from core import circumstances as C

    # a week of being ill says nothing about the plan (ADR-0179): neither down for what was missed nor up
    if C.of(task.subject_id, monday) & {C.ILL, C.RECOVERING}:
        return previous, ["ill"]
    down = [
        k
        for k, hit in (
            ("few", share < 0.5),
            ("hard", effort is not None and effort >= 8),
            ("mood", mood is not None and mood < 1.5),
            ("tired", feel is not None and feel <= 1),
        )
        if hit
    ]
    if down:
        level = previous - DOWN
    elif (
        share >= 0.8
        and len(feedback) >= 2
        and (effort is None or effort <= 6)
        and (mood is None or mood >= 2)
        and (feel is None or feel >= 2)
    ):
        level, down = previous + UP, ["steady"]
    else:
        return previous, ["same"]
    bounded = max(bounds["low"], min(bounds["high"], level))
    return bounded, down + (["bound"] if bounded != level else [])


def _last(weeks: dict, before: str):
    earlier = [k for k in weeks if k < before]
    return weeks[max(earlier)] if earlier else None


def ensure_week(task, today: date) -> None:
    """Work out this week's level once, on the person's side (their plan page). Locked like the ticks (DA-22)."""
    if not enabled(task):
        return
    key = week_key(today)
    if key in task.spec["adapt"].get("weeks", {}):
        return
    from .models import Task

    with transaction.atomic(using=DATABASE):
        locked = Task.objects.select_for_update().get(pk=task.pk)
        spec = dict(locked.spec)
        adapt = dict(spec.get("adapt") or {})
        weeks = dict(adapt.get("weeks") or {})
        if key not in weeks:
            before = _last(weeks, key)
            previous = before["level"] if before else 100
            if _safety(task.subject_id, today):
                weeks[key] = {"level": previous, "why": ["safety"], "paused": True}
            elif before is None:
                weeks[key] = {"level": 100, "why": ["start"]}
            else:
                level, why = decide(locked, today, previous)
                weeks[key] = {"level": level, "why": why, "before": previous}
            adapt["weeks"] = weeks
            spec["adapt"] = adapt
            locked.spec = spec
            locked.save(update_fields=["spec"])
        task.spec = locked.spec


def keep(task, today: date) -> None:
    """The person's say: this week the amount of last week (their own answer comes first, as in Z4)."""
    if not enabled(task):
        return
    from .models import Task

    key = week_key(today)
    with transaction.atomic(using=DATABASE):
        locked = Task.objects.select_for_update().get(pk=task.pk)
        spec = dict(locked.spec)
        adapt = dict(spec["adapt"])
        weeks = dict(adapt.get("weeks") or {})
        entry = dict(weeks.get(key) or {})
        if entry and not entry.get("paused"):
            entry.update({"level": entry.get("before", entry["level"]), "why": ["kept"], "kept": True})
            weeks[key] = entry
            adapt["weeks"] = weeks
            spec["adapt"] = adapt
            locked.spec = spec
            locked.save(update_fields=["spec"])
        task.spec = locked.spec


def scaled(exercises: list[dict], level: int) -> list[dict]:
    """Reps and weight at ``level`` percent; sets and exercises stay."""
    found = []
    for e in exercises:
        e = dict(e)
        if e.get("reps"):
            e["reps"] = max(1, round(e["reps"] * level / 100))
        if e.get("weight_kg"):
            e["weight_kg"] = round(e["weight_kg"] * level / 100 * 2) / 2
        found.append(e)
    return found


def _week_start(key: str):
    try:
        year, week = key.split("-W")
        return date.fromisocalendar(int(year), int(week), 1)
    except ValueError:
        return None


def view(task, today: date) -> dict | None:
    """What both sides see: the stored weeks only (the professional's page never works anything out)."""
    if not enabled(task):
        return None
    adapt = task.spec["adapt"]
    weeks = adapt.get("weeks") or {}
    current = weeks.get(week_key(today)) or _last(weeks, week_key(today) + "~")
    level = current["level"] if current else 100
    return {
        "low": adapt["low"],
        "high": adapt["high"],
        "level": level,
        "why": [REASONS.get(k, k) for k in (current or {}).get("why", [])],
        "paused": bool(current and current.get("paused")),
        "kept": bool(current and current.get("kept")),
        "can_keep": bool(
            current
            and not current.get("paused")
            and not current.get("kept")
            and current.get("before") is not None
            and current.get("before") != level
        ),
        "exercises": scaled(task.spec.get("exercises", []), level),
        "history": [
            {"week": _week_start(k), "level": w["level"], "why": [REASONS.get(r, r) for r in w.get("why", [])]}
            for k, w in sorted(weeks.items(), reverse=True)[:12]
        ],
    }
