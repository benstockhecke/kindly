"""
Hevy in the common model (ADR-0015): what a workout and a body measurement
mean. Part of the Hevy source module (ADR-0030); raise a version whenever
what a mapper produces changes.
"""

from __future__ import annotations

from health.mapping import Ep, Result, add, aware_time, day_of, mapper, number
from health.models import Provenance


@mapper("hevy", "workouts", 1)
def hevy_workout(payload, record):
    start, end = aware_time(payload.get("start_time")), aware_time(payload.get("end_time"))
    if start is None:
        return Result(Provenance.APP)
    day = start.date()  # Hevy gives the offset of the place and time: its own local day
    exercises, volume, sets = [], 0.0, 0
    for ex in payload.get("exercises") or []:
        if not isinstance(ex, dict):
            continue
        rows = []
        for s in ex.get("sets") or []:
            if not isinstance(s, dict):
                continue
            row = {k: s.get(k) for k in ("type", "reps", "weight_kg", "rpe", "distance_meters", "duration_seconds")}
            rows.append(row)
            sets += 1
            if s.get("type") != "warmup" and number(s.get("reps")) and number(s.get("weight_kg")):
                volume += s["reps"] * s["weight_kg"]
        exercises.append({"template": ex.get("exercise_template_id"), "exercise": ex.get("title"), "sets": rows})
    observations = []
    if end and end > start:
        add(observations, "kindly:training.duration", (end - start).total_seconds() / 60, day, start=start, end=end)
    add(observations, "kindly:training.sets", sets, day, start=start, end=end)
    if volume:
        add(observations, "kindly:training.volume", volume, day, start=start, end=end)
    episode = Ep(
        "kindly:episode.training",
        day,
        start=start,
        end=end,
        detail={"activity": "strength_training", "exercises": exercises},
        observations=observations,
    )
    return Result(Provenance.APP, episodes=[episode])


@mapper("hevy", "body_measurements", 1)
def hevy_body(payload, record):
    day = day_of(payload.get("date"))
    observations = []
    if day:
        add(observations, "loinc:29463-7", payload.get("weight_kg"), day)
        add(observations, "loinc:41982-0", payload.get("fat_percent"), day)
    return Result(Provenance.SELF, observations=observations)
