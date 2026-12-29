"""
"What could do you good today" (Zielgruppen Z4, stage A; ADR-0126): two or three options for the day, each with
its reasons from the person's own data: training load (ADR-0055), sleep, HRV and resting heart rate against the
personal range (ADR-0028), muscle soreness (ADR-0081), and the person's own answer "How do you feel today?" (0-4).

The own answer comes first: where it and the measurements disagree, the options follow the answer and the
measurements are only mentioned. No "you must not", no traffic light, no words of illness; never a plan or a dose.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

FEEL = "kindly:training.feel"
FEELINGS = {
    0: gettext_lazy("exhausted"),
    1: gettext_lazy("tired"),
    2: gettext_lazy("so-so"),
    3: gettext_lazy("good"),
    4: gettext_lazy("full of energy"),
}
SLEEP, HRV, RESTING = "loinc:93832-4", "kindly:hrv.night_rmssd", "loinc:40443-4"
OPTIONS = {
    "rest": (
        gettext_lazy("A day of rest"),
        gettext_lazy("Nothing planned for the body; what you feel like is enough."),
    ),
    "walk": (gettext_lazy("A walk"), gettext_lazy("Twenty to forty minutes outside, at any pace.")),
    "easy": (
        gettext_lazy("An easy session"),
        gettext_lazy("Shorter and lighter than usual, so that talking stays easy."),
    ),
    "planned": (gettext_lazy("Your training as planned"), gettext_lazy("What you had in mind for today.")),
}
HARD_FORM = -10  # form (TSB) below this: the last days were clearly harder than the weeks before


def feeling_today(subject_id, today: date):
    from .models import Observation

    row = (
        Observation.objects.filter(subject_id=subject_id, concept_id=FEEL, day=today)
        .order_by("-start", "-id")
        .values_list("value", flat=True)
        .first()
    )
    return int(row) if row is not None else None


def save_feeling(request, value: int) -> None:
    from django.utils import timezone

    from .own import save

    save(
        request,
        "training",
        {FEEL: value},
        datetime.combine(timezone.localdate(), timezone.localtime().time()),
        warn=False,
    )


def _signals(subject_id, today: date) -> tuple[list[tuple], list[tuple]]:
    """Reasons from the data, each with its area (the assistant gets only those of its allowed areas):
    (towards rest, towards moving)."""
    from core.contributions import normal_ranges

    from . import load as L
    from . import soreness as SO

    rest, move = [], []
    latest = {}
    try:
        normal = normal_ranges(subject_id) or {}
        for code in (SLEEP, HRV, RESTING):
            entry = normal.get(code)
            if entry and entry.get("latest"):
                latest[code] = entry["latest"]
            elif entry and entry.get("state"):
                latest[code] = entry
    except Exception:  # noqa: BLE001 - no normal range yet: the card works without it
        latest = {}
    if latest.get(HRV, {}).get("state") == "below":
        rest.append(("vitals", _("Your night HRV is below your usual range this week.")))
    if latest.get(RESTING, {}).get("state") == "above":
        rest.append(("vitals", _("Your resting heart rate is above your usual range this week.")))
    if latest.get(SLEEP, {}).get("state") == "below":
        rest.append(("sleep", _("You slept less than usual this week.")))
    series = L.series(subject_id, today, days=14)
    if series and series["tsb"] < HARD_FORM:
        rest.append(("training", _("The last days were harder than the weeks before.")))
    sore = [k for k, level in SO.today(subject_id, today).items() if level >= 2]
    if sore:
        rest.append(("training", _("You noted clear muscle soreness today.")))
    load, _code = L.daily_load(subject_id, today - timedelta(days=14), today)
    trained = [d for d, v in load.items() if v > 0]
    if trained and (today - max(trained)).days >= 3:
        move.append(("training", _("Your last training was %(n)s days ago.") % {"n": (today - max(trained)).days}))
    return rest, move


def options(subject_id, today: date) -> dict:
    from core import circumstances as C

    now = C.of(subject_id, today)
    ill, gentle = C.ILL in now, bool(now & {C.RECOVERING, C.POSTPARTUM, C.PACING})
    feel = feeling_today(subject_id, today)
    rest, move = _signals(subject_id, today)
    if ill or gentle or C.PREGNANT in now:
        move = []  # no reason from the numbers to do more (ADR-0179): the circumstances explain a pause
    if ill:
        rest.insert(0, ("body", _("You noted that you are ill.")))
    result = {
        "feel": feel,
        "feel_label": FEELINGS.get(feel, ""),
        "rest": [t for _a, t in rest],
        "move": [t for _a, t in move],
        "areas": {a for a, _t in rest + move},
        "_rest": rest,
        "_move": move,
        "options": [],
        "differs": False,
        "feelings": FEELINGS.items(),
    }
    if feel is None:
        return result  # ask first: the own answer comes before the numbers
    if feel <= 1:
        keys = ["rest", "walk"]
        result["differs"] = not rest  # the numbers look fine, the person feels tired: the feeling counts
    elif feel == 2:
        keys = ["walk", "easy"] + (["rest"] if len(rest) >= 2 else [])
    else:
        keys = ["planned", "easy"] + (["walk"] if rest else [])
        result["differs"] = len(rest) >= 2  # the numbers point to rest, the person feels good: the feeling counts
    if ill:
        # ill (the person's own note, ADR-0179): rest, and a walk for who feels like it; never training
        keys = ["rest"] + (["walk"] if feel >= 2 else [])
        result["differs"] = False
    elif gentle:
        # just well again, the first weeks after a birth, dividing one's energy: nothing that asks for more
        keys = [k for k in keys if k != "planned"] or ["rest"]
        if "walk" not in keys and "rest" not in keys:
            keys.append("walk")
    result["options"] = [{"key": k, "title": OPTIONS[k][0], "text": OPTIONS[k][1]} for k in keys]
    return result


def for_assistant(subject_id, today: date, domains: set) -> dict:
    """The same card in words for the assistant: only reasons of the areas the person allowed it (``domains``);
    never mood or diary."""
    found = options(subject_id, today)
    return {
        "feeling_today": str(found["feel_label"]) if found["feel"] is not None else None,
        "options": [f"{o['title']}: {o['text']}" for o in found["options"]],
        "reasons_rest": [str(t) for a, t in found["_rest"] if a in domains],
        "reasons_move": [str(t) for a, t in found["_move"] if a in domains],
        "rule": "The person's own answer comes first; where it and the measurements disagree, follow the answer. "
        "Offer options, never forbid; no plan, no dose, no words of illness.",
    }
