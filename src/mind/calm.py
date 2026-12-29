"""
Stress and mindfulness (ADR-0066): short exercises and what the person's
own entries show about stress.

The exercises are short (1 to 10 minutes) and written by kindly, after
well-studied forms: watching the breath and the body scan (as in
mindfulness courses), the three-minute breathing space (from MBCT), slow
breathing at about six breaths a minute, cyclic sighing (Balban et al. 2023),
grounding with the senses. Before and after, a quick "how tense now?"
(0 to 10): over weeks this shows which exercise helps the person, like the
skills kit (ADR-0061). No streaks, no pressure: stopping is always fine
(meditation can, rarely, raise anxiety; Farias et al. 2020).

A practice is a raw record of the data type "mind_practice" in the area
"wellbeing": {"exercise", "minutes", "before", "after"}.
"""

from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from health.manual import ACCOUNT, SOURCE
from sources.models import RawRecord
from sources.sync import payload_hash

PRACTICE = "mind_practice"
STRESS_NOW, STRESS_DAY = "kindly:mind.stress", "kindly:mind.stress_day"
GARMIN_STRESS = "kindly:stress.avg"
HIGH_STRESS = 60  # of 100: entries counted for "what goes with stress"
MIN_PRACTICES = 2  # per exercise before kindly says anything about it


@dataclass(frozen=True)
class Exercise:
    key: str
    title: object
    minutes: int
    summary: object
    steps: tuple
    origin: object
    breath: bool = False  # show the breathing circle


EXERCISES = {
    e.key: e
    for e in (
        Exercise(
            "space",
            _("Three-minute breathing space"),
            3,
            _("A short pause in three steps, for in between."),
            (
                _(
                    "Sit upright and close your eyes or lower your gaze. What is here right now? Thoughts, feelings, "
                    "sensations in the body: notice them without changing anything."
                ),
                _(
                    "Gather your attention on the breath: the air flowing in and out, the belly rising and falling. "
                    "When your mind wanders, gently come back."
                ),
                _(
                    "Widen your attention to the whole body, your posture, your face. Then open your eyes and take "
                    "this calm into the next thing you do."
                ),
            ),
            _("From mindfulness-based cognitive therapy (MBCT)."),
        ),
        Exercise(
            "slow",
            _("Breathe slowly"),
            5,
            _("About six breaths a minute: in while the circle grows, out while it shrinks."),
            (
                _("Sit or lie comfortably. Breathe through the nose if you can."),
                _("Breathe in while the circle grows, out while it shrinks: about five seconds each."),
                _("If you feel dizzy, breathe normally again."),
            ),
            _("Slow breathing calms the heart rate; studies show small to moderate effects on anxiety."),
            breath=True,
        ),
        Exercise(
            "sigh",
            _("Double breath in, long breath out"),
            5,
            _("Cyclic sighing: two breaths in through the nose, one long breath out through the mouth."),
            (
                _("Breathe in through the nose until the lungs are nearly full."),
                _("Without breathing out, take a second short breath in through the nose."),
                _("Breathe out slowly through the mouth, longer than you breathed in. Repeat for a few minutes."),
            ),
            _("Studied at Stanford (Balban et al. 2023); the effect on mood has not yet been confirmed by others."),
        ),
        Exercise(
            "breath",
            _("Watch the breath"),
            5,
            _("Simply notice the breath, without changing it."),
            (
                _("Sit comfortably, close your eyes or rest your gaze on the floor."),
                _("Notice where you feel the breath most clearly: nose, chest or belly. Stay with it."),
                _(
                    "Thoughts will come: that is normal. Notice where your mind went and gently come back to the "
                    "breath, again and again."
                ),
                _("At the end, take a deep breath and open your eyes."),
            ),
            _("The basic exercise of mindfulness courses (MBSR)."),
        ),
        Exercise(
            "body",
            _("Short body scan"),
            8,
            _("Wander through the body with your attention, from the feet to the head."),
            (
                _("Lie or sit comfortably and notice the contact with the floor or the chair."),
                _(
                    "Bring your attention to your feet: warmth, pressure, tingling, or nothing at all. Everything is "
                    "fine as it is."
                ),
                _("Move slowly up: legs, belly, back, hands, arms, shoulders, neck, face."),
                _("Where you find tension, breathe towards it, without wanting to change it."),
                _("End by feeling the whole body breathing."),
            ),
            _("Part of mindfulness courses (MBSR)."),
        ),
        Exercise(
            "walk",
            _("Walk mindfully"),
            10,
            _("Walk slowly and feel each step."),
            (
                _("Walk slowly, inside or outside, a few metres back and forth is enough."),
                _("Feel how the foot lifts, moves and touches the ground again."),
                _("When thoughts pull you away, notice it and come back to the next step."),
                _("At the end, stand still for a moment and notice how you feel."),
            ),
            _("Part of mindfulness courses; good when sitting still is hard."),
        ),
        Exercise(
            "senses",
            _("5-4-3-2-1: arrive in the moment"),
            2,
            _("Ground yourself with the senses when thoughts are racing."),
            (
                _("Name five things you can see."),
                _("Four things you can feel: the chair, your clothes, the air."),
                _("Three things you can hear."),
                _("Two things you can smell, and one you can taste."),
            ),
            _("A grounding exercise used in therapy for anxiety and strong feelings."),
        ),
    )
}


def save_practice(subject_id, exercise: str, minutes: int, before: int | None, after: int | None) -> RawRecord:
    now = timezone.now()
    payload = {
        "exercise": exercise,
        "minutes": minutes,
        "before": before,
        "after": after,
        "at": timezone.localtime(now).isoformat(timespec="minutes"),
    }
    return RawRecord.objects.create(
        subject_id=subject_id,
        source=SOURCE,
        external_account_id=ACCOUNT,
        data_type=PRACTICE,
        source_key=f"practice-{uuid.uuid4()}",
        payload=payload,
        payload_sha256=payload_hash(payload),
        occurred_at=now,
        occurred_tz=timezone.get_current_timezone_name(),
        first_seen_at=now,
        last_seen_at=now,
    )


def practices(subject_id, since: date) -> list[dict]:
    rows = RawRecord.objects.filter(
        subject_id=subject_id, source=SOURCE, data_type=PRACTICE, deleted_at__isnull=True, occurred_at__date__gte=since
    ).order_by("-occurred_at")
    return [{**r.payload, "day": timezone.localtime(r.occurred_at).date()} for r in rows]


def what_helps(found: list[dict]) -> list[dict]:
    """Per exercise: how often, and how much calmer afterwards (0 to 10)."""
    by_key: dict = {}
    for p in found:
        if p.get("exercise") in EXERCISES:
            by_key.setdefault(p["exercise"], []).append(p)
    result = []
    for key, items in by_key.items():
        rated = [p["before"] - p["after"] for p in items if p.get("before") is not None and p.get("after") is not None]
        result.append(
            {
                "exercise": EXERCISES[key],
                "count": len(items),
                "minutes": sum(p.get("minutes") or 0 for p in items),
                "calmer": round(mean(rated), 1) if len(rated) >= MIN_PRACTICES else None,
                "rated": len(rated),
            }
        )
    return sorted(result, key=lambda r: (r["calmer"] is None, -(r["calmer"] or 0), -r["count"]))


def _daily(subject_id, code, start: date, end: date) -> dict:
    from goals.service import daily

    return daily(subject_id, code, start, end)


def overview(subject_id, today: date, days: int = 28) -> dict:
    """The person's stress over the last weeks: as felt, as the watch
    measures it, where it comes from, what helps."""
    from . import diary
    from .topics import CONTEXT

    start = today - timedelta(days=days - 1)
    before = start - timedelta(days=days)
    felt = _daily(subject_id, STRESS_DAY, start, today) or _daily(subject_id, STRESS_NOW, start, today)
    felt_before = _daily(subject_id, STRESS_DAY, before, start - timedelta(days=1)) or _daily(
        subject_id, STRESS_NOW, before, start - timedelta(days=1)
    )
    body = _daily(subject_id, GARMIN_STRESS, start, today)
    result = {
        "days": days,
        "felt": round(mean(felt.values())) if felt else None,
        "felt_days": len(felt),
        "felt_before": round(mean(felt_before.values())) if felt_before else None,
        "body": round(mean(body.values())) if body else None,
        "body_days": len(body),
    }
    # Where stress comes from: what was going on in entries with high stress,
    # against all entries.
    high, all_entries = Counter(), 0
    n_high = 0
    for entry in diary.recent(subject_id, start, today):
        stress = next((a["value"] for a in entry["answers"] if a["q"] in ("stress.now", "stress.day")), None)
        if stress is None:
            continue
        all_entries += 1
        if stress >= HIGH_STRESS:
            n_high += 1
            high.update(set(entry["context"]))
    result["sources"] = [{"label": CONTEXT[k], "count": n} for k, n in high.most_common(5) if k in CONTEXT]
    result["high_entries"], result["entries"] = n_high, all_entries
    found = practices(subject_id, start)
    result["helps"] = what_helps(practices(subject_id, today - timedelta(days=365)))
    result["practised_days"] = len({p["day"] for p in found})
    result["practised_minutes"] = sum(p.get("minutes") or 0 for p in found)
    return result
