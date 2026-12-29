"""
Muscle soreness on a body map (ADR-0081): the start page widget shows a
stylised body from the front and the back; a tap on a muscle group steps
through none, light, clear and strong. Saving stores the groups as own
entries of the area training (health.own), plus the strongest of the day,
so a day without soreness is recorded too (0).

Groups trained the day before are marked on the map, from Hevy's workouts
and the muscle group of each exercise template.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

MAX = "kindly:soreness.max"
LEVELS = (0, 1, 2, 3)
LEVEL_NAMES = {0: gettext_lazy("none"), 1: gettext_lazy("light"), 2: gettext_lazy("clear"), 3: gettext_lazy("strong")}

# key, name, side of the body ("front", "back" or both)
MUSCLES = (
    ("traps", gettext_lazy("Neck"), ("back",)),
    ("shoulders", gettext_lazy("Shoulders"), ("front", "back")),
    ("chest", gettext_lazy("Chest"), ("front",)),
    ("biceps", gettext_lazy("Biceps"), ("front",)),
    ("triceps", gettext_lazy("Triceps"), ("back",)),
    ("forearms", gettext_lazy("Forearms"), ("front", "back")),
    ("abs", gettext_lazy("Abdomen"), ("front",)),
    ("upper_back", gettext_lazy("Upper back"), ("back",)),
    ("lower_back", gettext_lazy("Lower back"), ("back",)),
    ("glutes", gettext_lazy("Glutes"), ("back",)),
    ("quads", gettext_lazy("Front of the thighs"), ("front",)),
    ("hamstrings", gettext_lazy("Back of the thighs"), ("back",)),
    ("calves", gettext_lazy("Calves"), ("back",)),
)
KEYS = tuple(m[0] for m in MUSCLES)

# Hevy's muscle groups (exercise templates) -> ours; cardio, full_body, other: none.
HEVY = {
    "abdominals": "abs",
    "abductors": "glutes",
    "adductors": "quads",
    "biceps": "biceps",
    "calves": "calves",
    "chest": "chest",
    "forearms": "forearms",
    "glutes": "glutes",
    "hamstrings": "hamstrings",
    "lats": "upper_back",
    "lower_back": "lower_back",
    "neck": "traps",
    "quadriceps": "quads",
    "shoulders": "shoulders",
    "traps": "traps",
    "triceps": "triceps",
    "upper_back": "upper_back",
}


def code(key: str) -> str:
    return f"kindly:soreness.{key}"


def today(subject_id, day: date) -> dict:
    """The levels saved for the day (the last entry counts), {key: level}."""
    return saved_on(subject_id, day)[0]


def saved_on(subject_id, day: date) -> tuple[dict, datetime | None]:
    """The levels saved for the day and when they were saved."""
    from sources.models import RawRecord

    from .manual import SOURCE, entry_type

    records = RawRecord.objects.filter(
        subject_id=subject_id,
        source=SOURCE,
        data_type=entry_type("training"),
        deleted_at__isnull=True,
        payload__values__has_key=MAX,
    ).order_by("-occurred_at", "-first_seen_at")
    for record in records[:20]:
        moment = record.occurred_at and timezone.localtime(record.occurred_at)
        if moment and moment.date() == day:
            values = record.payload.get("values") or {}
            return {k: int(values.get(code(k)) or 0) for k in KEYS}, timezone.localtime(record.first_seen_at)
        if moment and moment.date() < day:
            break
    return {}, None


def trained(subject_id, day: date) -> set[str]:
    """The muscle groups of Hevy workouts on this day."""
    from sources.models import RawRecord

    start = timezone.make_aware(datetime.combine(day, datetime.min.time()))
    end = start + timedelta(days=1)
    workouts = RawRecord.objects.filter(
        subject_id=subject_id,
        source="hevy",
        data_type="workouts",
        deleted_at__isnull=True,
        occurred_at__gte=start,
        occurred_at__lt=end,
    )
    templates = {
        ex.get("exercise_template_id")
        for w in workouts
        for ex in (w.payload.get("exercises") or [])
        if isinstance(ex, dict)
    }
    templates.discard(None)
    if not templates:
        return set()
    found = set()
    for payload in RawRecord.objects.filter(
        subject_id=subject_id,
        source="hevy",
        data_type="exercise_templates",
        deleted_at__isnull=True,
        source_key__in=list(templates),
    ).values_list("payload", flat=True):
        group = payload.get("primary_muscle_group")  # the secondary ones rarely bring soreness
        if group in HEVY:
            found.add(HEVY[group])
    return found


def widget(subject_id, day: date | None = None) -> dict:
    """The map of one day (today unless the person went back with the arrows);
    every day starts empty, and the time it was entered is shown (request, 2026-12-07."""
    now = timezone.localdate()
    day = min(day or now, now)
    levels, entered = saved_on(subject_id, day)
    marked = trained(subject_id, day - timedelta(days=1))
    muscles = [
        {
            "key": k,
            "name": name,
            "level": levels.get(k, 0),
            "level_name": LEVEL_NAMES[levels.get(k, 0)],
            "trained": k in marked,
        }
        for k, name, _sides in MUSCLES
    ]
    return {
        "muscles": muscles,
        "figures": figures(muscles),
        "levels": [(n, LEVEL_NAMES[n]) for n in LEVELS],
        "saved": bool(levels),
        "entered": entered,
        "day": day,
        "is_today": day == now,
        "previous": day - timedelta(days=1),
        "next": day + timedelta(days=1) if day < now else None,
        "next_is_today": day + timedelta(days=1) == now,
        "trained": [str(name) for k, name, _s in MUSCLES if k in marked],
    }


def payload(subject_id, day: date | None = None) -> dict:
    """The map of one day for the API (health/api.py: SorenessDay). The drawing goes along as it is: kindly's own
    constants of this module, nothing a person typed."""
    found = widget(subject_id, day)
    return {
        "day": found["day"],
        "is_today": found["is_today"],
        "previous": found["previous"],
        "next": found["next"],
        "entered": found["entered"],
        "muscles": [
            {k: (str(m[k]) if k == "name" else m[k]) for k in ("key", "name", "level", "trained")}
            for m in found["muscles"]
        ],
        "levels": [{"level": n, "name": str(name)} for n, name in found["levels"]],
        "trained": bool(found["trained"]),
        "figures": [
            {
                "side": f["side"],
                "label": str(f["label"]),
                "defs": str(f["defs"]),
                "outline": str(f["outline"]),
                "lines": str(f["lines"]),
                "shapes": [{"key": s["key"], "svg": str(s["svg"])} for s in f["shapes"]],
            }
            for f in found["figures"]
        ],
    }


def store(request, post) -> date:
    """The levels of one day from ``post`` (a field per muscle group, "day"); the day they were stored for. For the
    page and the API (health/api.py)."""
    from . import own

    values = {}
    for key in KEYS:
        try:
            level = int(post.get(key) or 0)
        except ValueError:
            level = 0
        if level in LEVELS and level:
            values[code(key)] = level
    values[MAX] = max(values.values(), default=0)
    now = timezone.localtime()
    try:
        day = min(date.fromisoformat(post.get("day", "")), now.date())
    except ValueError:
        day = now.date()
    moment = (
        now.replace(second=0, microsecond=0, tzinfo=None)
        if day == now.date()
        else datetime.combine(day, datetime.min.time().replace(hour=12))
    )
    own.save(request, "training", values, moment, warn=False)
    if values[MAX]:
        messages.success(request, _("Muscle soreness saved."))
    else:
        messages.success(request, _("Saved: no muscle soreness on this day."))
    return day


@login_required
@require_POST
def save(request):
    from django.urls import reverse

    day = store(request, request.POST)
    now = timezone.localtime()
    return redirect(reverse("home") + ("" if day == now.date() else f"?sore={day.isoformat()}") + "#soreness")


# The body (viewBox 0 0 100 206 per side), drawn by hand after the style Ben
# chose (2026-12-07): a light figure with visible muscle definition, each
# muscle group made of its heads, shaded by an SVG lighting filter so that it
# looks rounded; sore groups turn orange. Paths are drawn for the left half
# and mirrored at x = 50. Own drawing, no third-party artwork.
SHADE = 'filter="url(#bm-shade)"'


def mirror(d: str) -> str:
    """The same path on the other side (x -> 100 - x); drawn, not transformed,
    so the light falls on both sides from the same direction."""
    tokens, out, n = re.findall(r"[A-Za-z]|-?\d+(?:\.\d+)?", d), [], 0
    for t in tokens:
        if t.isalpha():
            out.append(t)
            continue
        out.append(f"{100 - float(t):g}" if n % 2 == 0 else t)
        n += 1
    return " ".join(out)


DEFS = (
    '<defs><filter id="bm-shade" x="-15%" y="-15%" width="130%" height="130%" color-interpolation-filters="sRGB">'
    '<feGaussianBlur in="SourceAlpha" stdDeviation="1.4" result="blur"/>'
    '<feSpecularLighting in="blur" surfaceScale="2.2" specularConstant="0.55" specularExponent="16" '
    'lighting-color="#ffffff" result="light"><feDistantLight azimuth="235" elevation="48"/></feSpecularLighting>'
    '<feComposite in="light" in2="SourceAlpha" operator="in" result="lit"/>'
    '<feComposite in="SourceGraphic" in2="lit" operator="arithmetic" k1="0" k2="1" k3="0.6" k4="0"/>'
    "</filter></defs>"
)


def _p(*ds: str) -> str:
    return "".join(f'<path {SHADE} d="{d}"/>' for d in ds)


def _both(*ds: str) -> str:
    """Muscle heads on the left and, mirrored, on the right side."""
    return _p(*ds) + _p(*(mirror(d) for d in ds))


_HEAD = (
    "M50 3.2 C44.6 3.2 41.6 7.4 41.8 12.8 C42 17 43.4 20.4 46 22.6 C47.4 23.8 48.6 24.4 50 24.4 "
    "C51.4 24.4 52.6 23.8 54 22.6 C56.6 20.4 58 17 58.2 12.8 C58.4 7.4 55.4 3.2 50 3.2 Z"
)
_HALF = (
    "M50 24 L46.4 23.6 C46.4 26.6 45.6 29 44 30 C40 31.5 35 32 31.5 33.5 C27.5 35 25.3 38.5 24.8 42.5 "
    "C24.4 47 24.1 52 23.3 57 C22.5 62 21.5 66 21 70 C20 77 18.5 85 18 93 C17.8 96 17.5 99 17.8 101 "
    "C16.5 103 15.8 107 17 110 C18 112.5 20.5 112.5 21.5 110 C22.5 107 23 104 22.8 101 "
    "C23.6 95 25.5 86 26.8 78 C27.3 74 27.8 70 28.2 66 C29 60 29.5 55 30.2 51 C30.5 56 31 61 31.5 66 "
    "C32 72 33.5 77 33.6 82 C33.8 87 32.5 91 32.6 95 C32.4 104 33 113 34.5 122 C35.5 130 36.5 136 37 142 "
    "C37.2 146 36 152 35.8 158 C35.4 166 37 174 38 182 C38.4 188 38.2 192 38 195 "
    "C36.5 197 34.5 199 35.5 200.5 C37 202 42 202 44.5 200.5 C45 198 44.6 195 44.8 192 "
    "C45.2 184 46.8 172 46.6 162 C46.4 154 46.8 148 47 144 C47.5 134 48.5 122 49 112 C49.3 108 49.6 106 50 105 Z"
)
OUTLINE = (
    f'<path {SHADE} d="{_HEAD}"/><ellipse {SHADE} cx="41.6" cy="13.5" rx="1.4" ry="2.8"/>'
    f'<ellipse {SHADE} cx="58.4" cy="13.5" rx="1.4" ry="2.8"/>'
    f'<path {SHADE} d="{_HALF}"/><path {SHADE} d="{mirror(_HALF)}"/>'
)

# definition lines that are no muscle group of their own (not tappable)
_FRONT_LINES = (
    "M36.5 31.8 C40.5 32.8 45 33.3 49.2 33.1",
    "M46.6 24.4 C47.2 27 48 29.4 49 31.6",
    "M38.4 137.2 C39.6 134.8 43.2 134.6 44.6 137.4 C45 140.8 43.2 143.4 41.4 143.2 C39.4 143 38.2 140.4 38.4 137.2 Z",
    "M40.6 146 C40.8 158 41.2 172 41.8 186",
    "M36.4 92.6 C40 97 44.6 101 49.4 103.4",
)
_BACK_LINES = ("M50 60 L50 90", "M35.6 41.4 C37.6 46 40.6 49.4 44.4 51.2", "M38.6 140.4 C40.6 141.6 43 141.6 45 140.4")
LINES = {
    side: "".join(f'<path d="{d}"/><path d="{mirror(d)}"/>' for d in ds)
    for side, ds in (("front", _FRONT_LINES), ("back", _BACK_LINES))
}

DELTOID = (
    "M31.8 33.4 C27.4 34.2 24.8 37.8 24.6 42.6 C24.6 46.4 26 49 28.4 49.6 C29.6 46 31.2 41.8 33.6 38.6 "
    "C34.4 37.2 33.6 34.2 31.8 33.4 Z"
)
UPPER_ARM = (
    "M24.6 48.4 C23.6 54 23.6 60.6 25 66 C26.6 67.8 29 67 29.8 63.6 C30.4 58.4 30.4 53 29.6 49.4 "
    "C28.4 47.4 25.8 47.2 24.6 48.4 Z"
)
FOREARM = (
    "M21 69.6 C19.8 76 18.6 83.6 18.6 91 C19.6 92.8 21.4 92.2 22.2 90 C23.8 84 25.2 77.4 26.2 71.6 C25.2 68.6 22.2 68.2 21 69.6 Z",
    "M26.4 70.4 C25.8 77 24.2 84 23 90.4 C23.8 91.6 24.8 91 25.2 89.8 C26.6 84 27.6 77.6 28 71.8 C27.6 70.2 26.8 69.8 26.4 70.4 Z",
)
_ABS = tuple(
    f"M{44.4} {top} C{44.4} {top - 0.6} {45} {top - 1} {45.6} {top - 1} L{48.6} {top - 1} "
    f"C{49.1} {top - 1} {49.4} {top - 0.7} {49.4} {top - 0.2} L{49.4} {bottom} L{44.8} {bottom} "
    f"C{44.5} {bottom} {44.3} {bottom - 0.3} {44.3} {bottom - 0.6} Z"
    for top, bottom in ((52.6, 58.2), (60, 65.6), (67.4, 73), (74.8, 84.4))
)

SHAPES = {
    "front": (
        ("shoulders", _both(DELTOID)),
        (
            "chest",
            _both(
                "M34.4 36.6 C38.6 35.2 44.4 35 49.4 36.4 L49.4 48.2 C46.4 50.6 40.4 51.4 36.2 49.2 "
                "C33.8 47.6 32.6 44.6 32.8 41.6 C33 39.4 33.6 37.6 34.4 36.6 Z"
            ),
        ),
        ("biceps", _both(UPPER_ARM)),
        ("forearms", _both(*FOREARM)),
        (
            "abs",
            _both(
                *_ABS,
                "M33.2 52 C34.6 58 35.4 66 34.8 74 C34.4 80 33.8 84 34.4 88 C37.4 87 40.6 84.6 42.4 81 "
                "L42.6 56 C40 54 36 52.4 33.2 52 Z",
            ),
        ),
        (
            "quads",
            _both(
                "M33.6 97 C32.6 108 33.4 121 36.2 132 C37.4 135.4 39.6 135.8 40.6 133 C40.8 121 40.2 108 38.8 99 "
                "C37.4 96.4 35 95.8 33.6 97 Z",
                "M39.4 97.6 C40.8 108 41.4 120 41.2 131.4 C42 134.6 43.8 135 45 132.4 C46.4 122 47 110 46.2 100.4 "
                "C44.4 97 41.4 96.4 39.4 97.6 Z",
                "M45 118.4 C47.6 120 48.8 124.6 48.2 129.6 C47.6 134 45.6 136.8 43.6 136 C43.8 130 44 123.6 45 118.4 Z",
                "M46.4 100.6 C47.8 104 48.8 109 48.8 114 L48.6 118 C47.6 117 46.4 116.8 45.6 117.4 C46.4 112 46.8 106 46.4 100.6 Z",
            ),
        ),
    ),
    "back": (
        (
            "traps",
            _p(
                "M50 24 C48.4 26.6 46.2 29.6 42.8 31 C39 32.6 35.2 33.6 33.4 35.2 C37 37.4 41.6 41 44.6 46 "
                "C46.4 50 48.2 56 50 60 C51.8 56 53.6 50 55.4 46 C58.4 41 63 37.4 66.6 35.2 C64.8 33.6 61 32.6 "
                "57.2 31 C53.8 29.6 51.6 26.6 50 24 Z"
            ),
        ),
        ("shoulders", _both(DELTOID)),
        (
            "upper_back",
            _both(
                "M33.4 40.8 C36.8 44.2 41.6 48.2 45 52 C47 56 48.4 61 49.2 66 L49.2 70.4 C45.4 74 40.4 77.4 "
                "35.6 79.6 C33.6 72.6 31.8 63 31.2 55.4 C30.8 49.6 31.6 44.4 33.4 40.8 Z"
            ),
        ),
        ("triceps", _both(UPPER_ARM)),
        ("forearms", _both(*FOREARM)),
        ("lower_back", _both("M45.2 70.6 C46.4 70 48.2 70 49.2 70.6 L49.4 86 C47.8 87.2 46 87 45 86 Z")),
        (
            "glutes",
            _both(
                "M33.6 88.4 C32.8 95 33.8 102.4 37.6 106.6 C41.6 109.4 46.8 108 49.4 103.6 L49.4 90.4 "
                "C46 86.6 38 85.8 33.6 88.4 Z"
            ),
        ),
        (
            "hamstrings",
            _both(
                "M34.6 109 C34 118 35.4 127.6 37.8 136 C39.2 139.4 41.6 139.4 42.2 136.2 C42.6 127 42 117 40.8 109.4 "
                "C39 107.6 36.4 107.6 34.6 109 Z",
                "M41.6 109.2 C43 117 43.8 126.4 43.4 136 C44.2 139 46.4 138.6 47.4 135 C48.6 126 49 117 48.6 109.8 "
                "C46.6 107.6 43.4 107.8 41.6 109.2 Z",
            ),
        ),
        (
            "calves",
            _both(
                "M36 146.4 C34.6 154 34.8 162.6 37 169.4 C38.4 172.4 40.8 172 41.2 168.8 C41.4 161 41.2 153.4 40.2 147 "
                "C39 144.6 37 144.6 36 146.4 Z",
                "M41.2 146.4 C42.4 153 42.6 161 42.2 169 C43 172.4 45.4 172.2 46.2 168.8 C47.4 161.6 47.4 154 46.6 147.4 "
                "C45.2 144.6 42.4 144.6 41.2 146.4 Z",
            ),
        ),
    ),
}


def figures(muscles: list[dict]) -> list[dict]:
    """Both sides of the map, each shape with its muscle's state."""
    from django.utils.safestring import mark_safe

    by_key = {m["key"]: m for m in muscles}
    return [
        {
            "side": side,
            "label": gettext_lazy("front") if side == "front" else gettext_lazy("back"),
            # S308: the drawing is kindly's own, constants of this module, nothing a person typed
            "outline": mark_safe(OUTLINE),  # noqa: S308
            "lines": mark_safe(LINES[side]),  # noqa: S308
            "defs": mark_safe(DEFS),  # noqa: S308
            "shapes": [{**by_key[key], "svg": mark_safe(svg)} for key, svg in SHAPES[side]],  # noqa: S308
        }
        for side in ("front", "back")
    ]
