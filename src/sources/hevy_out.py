"""
The assistant writes to Hevy (ADR-0188, request, 2026-12-16: "Der Assistent soll auch in Hevy schreiben können"): a new
routine, a changed routine, or a workout the person did. Like a task (sources.todo) or a habit (sources.habits_out):
the assistant only proposes, the person confirms in the chat, the web asks the worker, the worker holds the key and
writes.

Everything is checked here, in code, before the person sees the button and again when they press it: exercises are
the person's own Hevy exercise templates by their exact name (synced as raw records), the values of a set fit the
exercise's kind, the numbers are plausible, a routine to change exists, a workout lies in the past.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from django.utils import timezone

from .models import RawRecord, SourceAction, SourceConnection
from .tasks import title_ok

SOURCE = "hevy"
HEVY_WRITE = "hevy_write"
MOST_EXERCISES = 20
MOST_SETS = 12
SET_TYPES = ("normal", "warmup", "failure", "dropset")
RPE = (6, 7, 7.5, 8, 8.5, 9, 9.5, 10)
# What a set of each kind of exercise must give (Hevy's CustomExerciseType); weight is optional everywhere it fits.
NEEDS = {
    "weight_reps": ("reps",),
    "reps_only": ("reps",),
    "bodyweight_reps": ("reps",),
    "bodyweight_assisted_reps": ("reps",),
    "duration": ("duration_seconds",),
    "weight_duration": ("duration_seconds",),
    "distance_duration": ("distance_meters|duration_seconds",),
    "short_distance_weight": ("distance_meters",),
}
WEIGHTED = {"weight_reps", "bodyweight_reps", "bodyweight_assisted_reps", "weight_duration", "short_distance_weight"}


def connection(subject_id) -> SourceConnection | None:
    return SourceConnection.objects.filter(
        subject_id=subject_id, source=SOURCE, status=SourceConnection.Status.ACTIVE
    ).first()


def _payloads(subject_id, data_type: str) -> list[dict]:
    return [
        p
        for p in RawRecord.objects.filter(
            subject_id=subject_id, source=SOURCE, data_type=data_type, deleted_at__isnull=True
        ).values_list("payload", flat=True)
        if isinstance(p, dict) and p.get("id") not in (None, "")
    ]


def _normal(text) -> str:
    return " ".join(str(text).lower().replace("(", " ").replace(")", " ").split())


def templates(subject_id) -> dict[str, dict]:
    """The person's exercise templates by normalised name."""
    found = {}
    for p in _payloads(subject_id, "exercise_templates"):
        if p.get("title"):
            found[_normal(p["title"])] = p
    return found


def find_exercises(subject_id, query: str, muscle: str = "") -> list[dict]:
    """Templates whose name holds every word of ``query`` (and, if given, that train ``muscle``), at most 25."""
    words = _normal(query).split()
    muscle = _normal(muscle)
    hits = []
    for key, p in sorted(templates(subject_id).items()):
        if not all(w in key for w in words):
            continue
        muscles = [_normal(p.get("primary_muscle_group") or "")] + [
            _normal(m) for m in p.get("secondary_muscle_groups") or []
        ]
        if muscle and muscle not in muscles:
            continue
        hits.append(
            {
                "exercise": str(p["title"]),
                "kind": str(p.get("type") or ""),
                "muscle": str(p.get("primary_muscle_group") or ""),
                "equipment": str(p.get("equipment") or ""),
                "own": bool(p.get("is_custom")),
            }
        )
    # exact name first, then the shorter names
    hits.sort(key=lambda h: (_normal(h["exercise"]) != _normal(query), len(h["exercise"])))
    return hits[:25]


def folders(subject_id) -> dict[str, int]:
    return {
        _normal(p.get("title") or ""): p["id"]
        for p in _payloads(subject_id, "routine_folders")
        if p.get("title") and isinstance(p.get("id"), int)
    }


def routines(subject_id) -> list[dict]:
    """The person's routines as synced: what the assistant sees, and the base of a change."""
    names = {v: k for k, v in folders(subject_id).items()}
    found = []
    for p in _payloads(subject_id, "routines"):
        exercises = []
        for e in sorted(p.get("exercises") or [], key=lambda e: e.get("index") or 0):
            if not isinstance(e, dict):
                continue
            exercises.append(
                {
                    "exercise": str(e.get("title") or ""),
                    "rest_seconds": e.get("rest_seconds"),
                    "note": _notes_of(e)[0] if _notes_of(e) else "",
                    "sets": [_set_shown(s) for s in e.get("sets") or [] if isinstance(s, dict)],
                }
            )
        found.append(
            {
                "routine_id": str(p["id"]),
                "title": str(p.get("title") or ""),
                "folder": names.get(p.get("folder_id"), ""),
                "notes": str(p.get("notes") or ""),
                "exercises": exercises,
            }
        )
    return sorted(found, key=lambda r: r["title"].lower())


def _notes_of(e: dict) -> list[str]:
    pinned = [str(n.get("content")) for n in e.get("pinned_notes") or [] if isinstance(n, dict) and n.get("content")]
    return pinned or ([str(e["notes"])] if e.get("notes") else [])


def _set_shown(s: dict) -> dict:
    shown = {k: s[k] for k in ("type", "reps", "weight_kg", "duration_seconds", "distance_meters") if s.get(k)}
    if isinstance(s.get("rep_range"), dict) and s["rep_range"].get("start") and s["rep_range"].get("end"):
        shown["reps_from"], shown["reps_to"] = s["rep_range"]["start"], s["rep_range"]["end"]
    return shown


# --- checking what the assistant proposes -----------------------------------------------------------------------


def _number(value, low, high, whole: bool) -> float | int | None:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError
    if whole and value != int(value):
        raise ValueError
    if not low <= value <= high:
        raise ValueError
    return int(value) if whole else round(float(value), 2)


def _set(raw, kind: str, workout: bool) -> dict | str:
    if not isinstance(raw, dict):
        return "a set is an object"
    found: dict = {"type": raw.get("type") or "normal"}
    if found["type"] not in SET_TYPES:
        return f"set type one of {', '.join(SET_TYPES)}"
    limits = {
        "reps": (1, 500, True),
        "weight_kg": (0, 1000, False),
        "duration_seconds": (1, 6 * 3600, True),
        "distance_meters": (1, 300_000, True),
    }
    for field, (low, high, whole) in limits.items():
        if raw.get(field) is not None:
            try:
                found[field] = _number(raw[field], low, high, whole)
            except ValueError:
                return f"{field}: a number from {low} to {high}"
    if not workout and (raw.get("reps_from") is not None or raw.get("reps_to") is not None):
        try:
            start, end = _number(raw.get("reps_from"), 1, 500, True), _number(raw.get("reps_to"), 1, 500, True)
        except ValueError:
            return "reps_from and reps_to: whole numbers, both"
        if start >= end:
            return "reps_from below reps_to"
        found["rep_range"] = {"start": start, "end": end}
    if workout and raw.get("rpe") is not None:
        if raw["rpe"] not in RPE:
            return f"rpe one of {', '.join(f'{r:g}' for r in RPE)}"
        found["rpe"] = raw["rpe"]
    if not any(k in found for k in ("reps", "rep_range", "weight_kg", "duration_seconds", "distance_meters")):
        return "a set needs its values (reps, weight_kg, duration_seconds or distance_meters)"
    if "weight_kg" in found and kind and kind not in WEIGHTED:
        return f"this exercise ({kind}) takes no weight"
    for need in NEEDS.get(kind, ()):
        options = need.split("|")
        given = any(o in found for o in options) or ("reps" in options and "rep_range" in found)
        if not given:
            return f"this exercise ({kind}) needs {' or '.join(options)}" + (
                " (or reps_from and reps_to)" if "reps" in options and not workout else ""
            )
    return found


def _exercises(subject_id, raw, workout: bool) -> tuple[list[dict], str]:
    if not isinstance(raw, list) or not raw:
        return [], "give at least one exercise"
    if len(raw) > MOST_EXERCISES:
        return [], f"at most {MOST_EXERCISES} exercises"
    known = templates(subject_id)
    found = []
    for n, e in enumerate(raw, start=1):
        if not isinstance(e, dict):
            return [], f"exercise {n}: an object"
        template = known.get(_normal(e.get("exercise") or ""))
        if template is None:
            return [], (
                f"exercise {n}: '{str(e.get('exercise') or '')[:60]}' is not one of the person's Hevy exercises; "
                "look it up with find_hevy_exercises and use the exact name"
            )
        sets = e.get("sets")
        if not isinstance(sets, list) or not sets or len(sets) > MOST_SETS:
            return [], f"exercise {n}: 1 to {MOST_SETS} sets"
        kind = str(template.get("type") or "")
        checked = []
        for m, s in enumerate(sets, start=1):
            one = _set(s, kind, workout)
            if isinstance(one, str):
                return [], f"exercise {n}, set {m}: {one}"
            checked.append(one)
        item = {"exercise_template_id": str(template["id"]), "name": str(template["title"]), "sets": checked}
        if not workout:
            rest = e.get("rest_seconds", 90)
            try:
                item["rest_seconds"] = _number(rest, 0, 900, True)
            except ValueError:
                return [], f"exercise {n}: rest_seconds from 0 to 900"
        note = str(e.get("note") or "").strip()
        if len(note) > 300 or "\n\n\n" in note:
            return [], f"exercise {n}: a note of at most 300 characters"
        if note:
            item["note"] = note
        found.append(item)
    return found, ""


def _set_text(s: dict) -> str:
    parts = []
    if "rep_range" in s:
        parts.append(f"{s['rep_range']['start']}–{s['rep_range']['end']}×")
    elif "reps" in s:
        parts.append(f"{s['reps']}×")
    if "weight_kg" in s:
        parts.append(f"{s['weight_kg']:g} kg")
    if "distance_meters" in s:
        parts.append(f"{s['distance_meters']} m")
    if "duration_seconds" in s:
        minutes, seconds = divmod(s["duration_seconds"], 60)
        parts.append(f"{minutes}:{seconds:02d} min" if minutes else f"{seconds} s")
    if s.get("rpe"):
        parts.append(f"RPE {s['rpe']:g}")
    if s.get("type", "normal") != "normal":
        parts.append(f"({s['type']})")
    return " ".join(parts)


def _lines(exercises: list[dict]) -> list[str]:
    lines = []
    for e in exercises:
        texts = [_set_text(s) for s in e["sets"]]
        same = len(set(texts)) == 1
        sets = f"{len(texts)} × {texts[0]}" if same and len(texts) > 1 else ", ".join(texts)
        lines.append(f"{e['name']}: {sets}" + (f" – {e['note']}" if e.get("note") else ""))
    return lines


def check_routine(subject_id, args: dict) -> tuple[dict | None, str]:
    """A routine to create, or with ``routine_id`` to replace: (proposal, "") or (None, reason)."""
    from django.utils.translation import gettext as _

    if connection(subject_id) is None:
        return None, "Hevy is not connected"
    title = args.get("title")
    if not title_ok(title) or len(title.strip()) > 100:
        return None, "title: 3 to 100 characters, one line, no links"
    notes = str(args.get("notes") or "").strip()
    if len(notes) > 1000:
        return None, "notes: at most 1000 characters"
    exercises, reason = _exercises(subject_id, args.get("exercises"), workout=False)
    if reason:
        return None, reason
    routine_id = str(args.get("routine_id") or "")
    folder_id, folder_name = None, str(args.get("folder") or "").strip()
    known_folders = folders(subject_id)
    if routine_id:
        before = next((r for r in _payloads(subject_id, "routines") if str(r["id"]) == routine_id), None)
        if before is None:
            return None, "no routine with this routine_id; see get_hevy_routines"
        folder_id = before.get("folder_id")  # Hevy's PUT would otherwise move it to "My Routines"
        kept = {
            str(e.get("exercise_template_id")): _notes_of(e)
            for e in before.get("exercises") or []
            if isinstance(e, dict)
        }
        for e in exercises:  # an exercise kept keeps its pinned notes unless a new note is given
            if "note" not in e and kept.get(e["exercise_template_id"]):
                e["notes"] = kept[e["exercise_template_id"]]
    if folder_name:
        if _normal(folder_name) not in known_folders:
            return None, "unknown folder; the person's folders: " + (", ".join(sorted(known_folders)) or "none")
        folder_id = known_folders[_normal(folder_name)]
    routine = {"title": title.strip(), "notes": notes, "folder_id": folder_id, "exercises": exercises}
    count = len(exercises)
    label = (
        _("Change routine “%(title)s” in Hevy (%(count)d exercises)")
        if routine_id
        else _("Routine “%(title)s” in Hevy (%(count)d exercises)")
    ) % {"title": routine["title"], "count": count}
    return {
        "kind": "hevy",
        "op": "update_routine" if routine_id else "create_routine",
        "routine_id": routine_id,
        "routine": routine,
        "label": label,
        "lines": _lines(exercises),
        "button": _("Save in Hevy"),
        "done_button": _("Handed over to Hevy"),
    }, ""


def _moment(text) -> datetime:
    found = datetime.fromisoformat(str(text))
    return timezone.make_aware(found) if timezone.is_naive(found) else found


def check_workout(subject_id, args: dict, now: datetime | None = None) -> tuple[dict | None, str]:
    """A workout the person did, to log in Hevy: (proposal, "") or (None, reason)."""
    from django.utils.formats import date_format
    from django.utils.translation import gettext as _

    if connection(subject_id) is None:
        return None, "Hevy is not connected"
    title = args.get("title")
    if not title_ok(title) or len(title.strip()) > 100:
        return None, "title: 3 to 100 characters, one line, no links"
    try:
        start, end = _moment(args.get("start")), _moment(args.get("end"))
    except (TypeError, ValueError):
        return None, "start and end as YYYY-MM-DDTHH:MM (the person's local time)"
    now = now or timezone.now()
    if not start < end <= now + timedelta(minutes=10):
        return None, "start before end, and the workout is over (end not in the future)"
    if end - start > timedelta(hours=12) or start < now - timedelta(days=60):
        return None, "at most 12 hours long, at most 60 days ago"
    description = str(args.get("description") or "").strip()
    if len(description) > 1000:
        return None, "description: at most 1000 characters"
    exercises, reason = _exercises(subject_id, args.get("exercises"), workout=True)
    if reason:
        return None, reason
    private = args.get("private", True) is not False
    local = timezone.localtime(start)
    when = f"{date_format(local, 'SHORT_DATE_FORMAT')} {local:%H:%M}–{timezone.localtime(end):%H:%M}"
    workout = {
        "title": title.strip(),
        "description": description,
        "start_time": start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end_time": end.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "is_private": private,
        "exercises": exercises,
    }
    return {
        "kind": "hevy",
        "op": "create_workout",
        "workout": workout,
        "label": _("Workout “%(title)s”, %(when)s, in Hevy") % {"title": workout["title"], "when": when}
        + (" (" + _("private") + ")" if private else ""),
        "lines": _lines(exercises),
        "button": _("Log in Hevy"),
        "done_button": _("Handed over to Hevy"),
    }, ""


def _args_of(proposal: dict) -> dict:
    """The proposal back into the assistant's words, to check it again when the person presses the button."""
    if proposal.get("op") == "create_workout":
        w = proposal["workout"]
        return {
            "title": w["title"],
            "description": w.get("description", ""),
            "start": w["start_time"].replace("Z", "+00:00"),
            "end": w["end_time"].replace("Z", "+00:00"),
            "private": w.get("is_private", True),
            "exercises": [_args_exercise(e) for e in w["exercises"]],
        }
    r = proposal["routine"]
    return {
        "title": r["title"],
        "notes": r.get("notes", ""),
        "routine_id": proposal.get("routine_id", ""),
        "exercises": [_args_exercise(e) for e in r["exercises"]],
    }


def _args_exercise(e: dict) -> dict:
    sets = []
    for s in e["sets"]:
        one = {k: v for k, v in s.items() if k != "rep_range"}
        if "rep_range" in s:
            one["reps_from"], one["reps_to"] = s["rep_range"]["start"], s["rep_range"]["end"]
        sets.append(one)
    found = {"exercise": e["name"], "sets": sets, "rest_seconds": e.get("rest_seconds", 90)}
    if e.get("note"):
        found["note"] = e["note"]
    return found


def request(subject_id, proposal: dict) -> SourceAction | None:
    """The person confirmed: checked again (templates, routine, time may have changed), then the worker writes."""
    try:
        args = _args_of(proposal)
    except (KeyError, TypeError):
        return None
    if proposal.get("op") == "create_workout":
        found, _reason = check_workout(subject_id, args)
    elif proposal.get("op") in ("create_routine", "update_routine"):
        found, _reason = check_routine(subject_id, args)
        if found is not None and proposal.get("routine", {}).get("folder_id") is not None:
            found["routine"]["folder_id"] = proposal["routine"]["folder_id"]  # the folder as checked before
    else:
        return None
    conn = connection(subject_id)
    if found is None or conn is None or found["op"] != proposal.get("op"):
        return None
    payload = {"op": found["op"], "routine_id": found.get("routine_id", "")}
    payload["routine" if "routine" in found else "workout"] = found.get("routine") or found.get("workout")
    return SourceAction.objects.create(subject_id=subject_id, connection=conn, kind=HEVY_WRITE, payload=payload)


def run(action, adapter, credentials) -> dict:
    """In the worker: write what the person confirmed. What went wrong is kept without anything personal."""
    from .adapters import SourceError

    plan = action.payload
    try:
        if plan.get("op") == "create_workout" and hasattr(adapter, "create_workout"):
            return {"id": adapter.create_workout(credentials, plan["workout"])}
        if plan.get("op") == "create_routine" and hasattr(adapter, "create_routine"):
            return {"id": adapter.create_routine(credentials, plan["routine"])}
        if plan.get("op") == "update_routine" and plan.get("routine_id") and hasattr(adapter, "update_routine"):
            return {"id": adapter.update_routine(credentials, plan["routine_id"], plan["routine"])}
    except SourceError as exc:
        return {"error": str(exc)[:120], "detail": exc.detail}
    return {"error": "not_possible"}
