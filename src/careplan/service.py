"""
The plan (ADR-0051): tasks of the person, own ones or accepted suggestions,
each with its reminder; how they went (days ticked off, values measured).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import notes
from core.routers import DATABASE
from reminders.service import set_for_thing

from . import adapt
from .models import ACTIVE, DECLINED, ENDED, HOMEWORK, MEASURE, PACKAGE, QUESTIONNAIRE, SUGGESTED, TRAINING, Task

MEASURABLE = ("loinc:8480-6", "loinc:8462-4", "loinc:40443-4", "loinc:29463-7", "loinc:8310-5", "loinc:2339-0")
MAX_DAYS = 365
MAX_OPEN = 20


def ref(task) -> str:
    return f"task-{task.uid}"


def text(task) -> dict:
    try:
        found = notes.decrypt(task.box, subject_id=task.subject_id, ref=ref(task))
    except Exception:  # noqa: BLE001
        found = {}
    return {"title": found.get("title") or "–", "note": found.get("note", "")}


def _concepts():
    from health.models import Concept

    return Concept.objects.in_bulk(list(MEASURABLE))


def title(task) -> str:
    t = text(task)
    if task.kind == MEASURE:
        concept = _concepts().get(task.spec.get("concept"))
        return _("Measure: %(value)s") % {"value": concept.name if concept else "–"}
    if task.kind == QUESTIONNAIRE:
        from questionnaires.instruments import INSTRUMENTS

        instrument = INSTRUMENTS.get(task.spec.get("key"))
        return _("Questionnaire %(name)s") % {"name": instrument.name if instrument else "–"}
    if task.kind == PACKAGE:
        from core.modules import PACKAGES

        package = PACKAGES.get(task.spec.get("package"))
        return _("Package “%(name)s”") % {"name": package.name if package else "–"}
    return t["title"]


def read(post, *, today: date | None = None) -> tuple[dict | None, str]:
    """The fields of the form for a task: (fields, "") or (None, error)."""
    today = today or timezone.localdate()
    kind = post.get("kind")
    times = []
    for value in post.getlist("time")[:6]:
        try:
            times.append(datetime.strptime(value, "%H:%M").strftime("%H:%M"))
        except ValueError:
            continue
    weekdays = sorted({int(d) for d in post.getlist("weekday") if d.isdigit() and int(d) < 7})
    try:
        start = date.fromisoformat(post.get("start") or "")
    except ValueError:
        start = today
    try:
        days = max(1, min(MAX_DAYS, int(post.get("days") or 0))) if post.get("days") else None
    except ValueError:
        days = None
    fields = {
        "kind": kind,
        "title": (post.get("title") or "").strip()[:200],
        "note": (post.get("note") or "").strip()[:1000],
        "times": sorted(set(times)),
        "weekdays": [] if len(weekdays) == 7 else weekdays,
        "start": start,
        "end": start + timedelta(days=days - 1) if days else None,
        "spec": {},
    }
    if kind in (HOMEWORK, TRAINING):
        if not fields["title"]:
            return None, _("Please say what the task is.")
        if kind == TRAINING:
            exercises = _exercises(post)
            if not exercises:
                return None, _("Please enter at least one exercise.")
            fields["spec"] = {"exercises": exercises}
    elif kind == MEASURE:
        if post.get("concept") not in MEASURABLE:
            return None, _("Please choose what to measure.")
        if not fields["times"]:
            return None, _("Please give at least one time for measuring.")
        fields["spec"] = {"concept": post["concept"]}
    elif kind == QUESTIONNAIRE:
        from questionnaires.instruments import offered

        every = post.get("every") if post.get("every") in ("7", "14", "30") else "14"
        if post.get("key") not in offered():
            return None, _("Please choose a questionnaire.")
        fields["spec"] = {"key": post["key"], "every": int(every)}
        fields["times"] = fields["times"][:1] or ["19:00"]
        fields["weekdays"] = []
    elif kind == PACKAGE:  # ADR-0058: a professional recommends a package of modules
        from core.modules import PACKAGES

        if post.get("package") not in PACKAGES:
            return None, _("Please choose a package.")
        fields["spec"] = {"package": post["package"]}
        fields["times"], fields["weekdays"], fields["end"] = [], [], None
    else:
        return None, _("Please choose a kind of task.")
    return fields, ""


def _exercises(post) -> list[dict]:
    """Exercise rows of a training plan: name, sets, reps, weight."""

    def number(values, i, low, high, cast=int):
        from core.numbers import parse_or_none

        try:
            found = parse_or_none(values[i])
        except IndexError:
            return None
        if found is None or (cast is int and found != int(found)):
            return None
        value = cast(found)
        return value if low <= value <= high else None

    names, sets, reps, weights = (post.getlist(k) for k in ("ex_name", "ex_sets", "ex_reps", "ex_weight"))
    found = []
    for i, name in enumerate(names[:12]):
        name = name.strip()[:80]
        if name:
            found.append(
                {
                    "name": name,
                    "sets": number(sets, i, 1, 10) or 3,
                    "reps": number(reps, i, 1, 100),
                    "weight_kg": number(weights, i, 0, 500, float),
                }
            )
    return found


def build(subject_id, fields: dict, **extra) -> Task:
    fields = dict(fields)
    title_, note = fields.pop("title"), fields.pop("note")
    task = Task(subject_id=subject_id, **fields, **extra)
    task.box = notes.encrypt({"title": title_, "note": note}, subject_id=subject_id, ref=ref(task))
    return task


def remind(task) -> None:
    """The task's reminder while it is active; none otherwise."""
    active = task.status == ACTIVE and task.times
    if task.kind == QUESTIONNAIRE:
        set_for_thing(
            task.subject_id,
            "questionnaire",
            f"{task.spec.get('key')}:{task.spec.get('every', 14)}",
            task.times if active else [],
            start=task.start,
            end=task.end,
        )
    else:
        set_for_thing(
            task.subject_id,
            "task",
            str(task.uid),
            task.times if active else [],
            weekdays=task.weekdays,
            start=task.start,
            end=task.end,
        )


def create_own(subject_id, fields: dict) -> Task:
    task = build(subject_id, fields, status=ACTIVE)
    task.save()
    remind(task)
    return task


def decide(task, accept: bool) -> None:
    task.status = ACTIVE if accept else DECLINED
    task.save(update_fields=["status"])
    remind(task)
    replaced = (task.spec or {}).get("replaces")
    if accept and replaced:  # a changed plan from the professional (Zielgruppen Z5): the old one ends
        old = Task.objects.filter(subject_id=task.subject_id, uid=replaced, status=ACTIVE).first()
        if old is not None:
            end(old)


def end(task) -> None:
    task.status, task.end = ENDED, timezone.localdate()
    task.save(update_fields=["status", "end"])
    remind(task)


def delete(task) -> None:
    task.status = ENDED
    remind(task)
    task.delete()


def tick(task, day: date) -> None:
    """Mark a day done. The row is locked while the list changes, so two
    ticks at the same time both count (DA-22)."""
    with transaction.atomic(using=DATABASE):
        locked = Task.objects.select_for_update().get(pk=task.pk)
        if day.isoformat() not in locked.done_days:
            locked.done_days = sorted([*locked.done_days, day.isoformat()])
            locked.save(update_fields=["done_days"])
        task.done_days = locked.done_days


MOODS = {
    0: gettext_lazy("much worse"),
    1: gettext_lazy("a bit worse"),
    2: gettext_lazy("the same"),
    3: gettext_lazy("a bit better"),
    4: gettext_lazy("much better"),
}
FEEDBACK_DAYS = 7  # a session up to a week back can still get its "How was it?"


def give_feedback(task, day: date, effort: int | None, mood: int | None) -> None:
    """How a training session went (Zielgruppen Z5): effort 0-10, mood afterwards 0-4. Locked like the ticks."""
    entry = {}
    if effort is not None and 0 <= effort <= 10:
        entry["effort"] = effort
    if mood is not None and mood in MOODS:
        entry["mood"] = mood
    if not entry or day.isoformat() not in task.done_days:
        return
    with transaction.atomic(using=DATABASE):
        locked = Task.objects.select_for_update().get(pk=task.pk)
        locked.feedback = {**(locked.feedback or {}), day.isoformat(): entry}
        locked.save(update_fields=["feedback"])
        task.feedback = locked.feedback


def open_feedback(task, today: date) -> str | None:
    """The latest session of the last week ticked off without "How was it?" (training only)."""
    if task.kind != TRAINING:
        return None
    since = (today - timedelta(days=FEEDBACK_DAYS)).isoformat()
    waiting = [d for d in task.done_days if d >= since and d not in (task.feedback or {})]
    return max(waiting) if waiting else None


def feedback_rows(task, limit: int = 10) -> list[dict]:
    return [
        {"day": date.fromisoformat(d), "effort": f.get("effort"), "mood": MOODS.get(f.get("mood"), "")}
        for d, f in sorted((task.feedback or {}).items(), reverse=True)[:limit]
    ]


def _planned_days(task, today: date) -> list[date]:
    last = min(task.end or today, today)
    days, day = [], task.start
    while day <= last and len(days) < MAX_DAYS:
        if not task.weekdays or day.weekday() in task.weekdays:
            days.append(day)
        day += timedelta(days=1)
    return days


def progress(task, today: date | None = None) -> dict | None:
    """How it went so far: days ticked off (tasks), days with a measured value
    (measuring; readable values only), questionnaires filled in."""
    today = today or timezone.localdate()
    if task.status not in (ACTIVE, ENDED) or task.kind == PACKAGE:
        return None
    if task.kind == QUESTIONNAIRE:
        from health.models import Observation
        from questionnaires.instruments import INSTRUMENTS

        instrument = INSTRUMENTS.get(task.spec.get("key"))
        if instrument is None:
            return None
        n = Observation.objects.filter(
            subject_id=task.subject_id, concept_id=instrument.concept, day__gte=task.start
        ).count()
        return {"done": n, "planned": None}
    planned = _planned_days(task, today)
    done = {d for d in task.done_days if d >= task.start.isoformat()}
    if task.kind == MEASURE:
        from health.models import Observation

        done |= {
            d.isoformat()
            for d in Observation.objects.filter(
                subject_id=task.subject_id,
                concept_id=task.spec.get("concept"),
                day__gte=task.start,
                day__lte=task.end or today,
            ).values_list("day", flat=True)
        }
    return {"done": len(done & {d.isoformat() for d in planned}), "planned": len(planned)}


def describe(task) -> dict:
    t = text(task)
    return {
        "task": task,
        "uid": task.uid,
        "kind": task.kind,
        "kind_label": task.get_kind_display(),
        "title": title(task),
        "own_title": t["title"],
        "note": t["note"],
        "times": task.times,
        "weekdays": task.weekdays,
        "start": task.start,
        "end": task.end,
        "status": task.status,
        "status_label": task.get_status_display(),
        "origin": task.origin,
        "progress": progress(task),
        "feedback": feedback_rows(task) if task.kind == TRAINING else [],
        "replaces": (task.spec or {}).get("replaces"),
        "adapt": adapt.view(task, timezone.localdate()),
        "adapt_switch": adapt.switch(task),
    }


def suggest(share, viewer_subject_id, post) -> str:
    """A professional suggests a task (inside ``viewing``); "" when done."""
    from planner.suggest import allowed

    if not allowed(share):
        return _("This person has not allowed suggestions.")
    fields, error = read(post)
    if fields is None:
        return error
    if (
        Task.objects.filter(subject_id=share.subject_id, suggested_by=viewer_subject_id, status=SUGGESTED).count()
        >= MAX_OPEN
    ):
        return _("There are already %(n)s suggestions waiting for the person's decision.") % {"n": MAX_OPEN}
    replaces = post.get("replaces") or ""
    if (
        replaces
        and Task.objects.filter(
            subject_id=share.subject_id,
            suggested_by=viewer_subject_id,
            uid=replaces,
            status=ACTIVE,
            kind=fields["kind"],
        ).exists()
    ):
        fields["spec"] = {**fields["spec"], "replaces": replaces}  # Z5: the professional changes their plan
    bounds = adapt.read_bounds(post) if fields["kind"] == TRAINING else None
    if bounds:  # stage C (ADR-0135): kindly may adapt the amount within these bounds
        fields["spec"] = {**fields["spec"], "adapt": bounds}
    build(share.subject_id, fields, status=SUGGESTED, origin="professional", suggested_by=viewer_subject_id).save()
    return ""


def suggested_by(share, viewer_subject_id) -> list[dict]:
    return [
        describe(t)
        for t in Task.objects.filter(
            subject_id=share.subject_id, suggested_by=viewer_subject_id, origin="professional"
        ).order_by("-created_at")[:40]
    ]


def withdraw(share, viewer_subject_id, uid) -> bool:
    try:
        uid = uuid.UUID(str(uid))
    except ValueError:
        return False
    return bool(
        Task.objects.filter(
            subject_id=share.subject_id, suggested_by=viewer_subject_id, uid=uid, status=SUGGESTED
        ).delete()[0]
    )


def waiting(subject_id) -> int:
    return Task.objects.filter(subject_id=subject_id, status=SUGGESTED).exclude(kind=PACKAGE).count()


def packages_waiting(subject_id) -> int:
    return Task.objects.filter(subject_id=subject_id, status=SUGGESTED, kind=PACKAGE).count()
