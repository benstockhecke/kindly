"""
Skills for tension (ADR-0042), in kindly's own words. The names of skills
and acronyms are common knowledge; texts and worksheets of the DBT manuals
are protected and are not used.

Zones: the person sets two limits (default 40 and 70). Below the first,
skills that need a clear head; in between, skills that bring attention back;
above the second, strong body-based skills, because thinking hardly works
then. The 70 comes from German clinical practice, not from studies: it is a
default the person (and their therapist) adjust.
"""

from __future__ import annotations

from django.utils.translation import gettext_lazy as _

LOW, MID, HIGH = "low", "mid", "high"
ZONES = {LOW: _("low tension"), MID: _("medium tension"), HIGH: _("high tension")}
DEFAULT_LIMITS = {"mid": 40, "high": 70}
CAUTION = _("Not with heart disease, heart rhythm problems or an eating disorder; if in doubt, ask your doctor first.")

# key: (name, zone, what it is, caution?)
CATALOGUE = {
    "cold": (
        _("Cold"),
        HIGH,
        _(
            "Cold water on the face or a cool pack on the eyes for 15-30 seconds, holding your "
            "breath: slows the heart within moments."
        ),
        True,
    ),
    "exercise": (
        _("Move hard and briefly"),
        HIGH,
        _("A few minutes of strong movement, such as running up the stairs or jumping jacks, burns off tension."),
        True,
    ),
    "senses": (
        _("Strong sensation"),
        HIGH,
        _(
            "Something sharp, sour or loud for the senses: chili, a sour sweet, a "
            "rubber band on the wrist, very cold or very hot (not burning)."
        ),
        False,
    ),
    "breathe": (
        _("Breathe slowly"),
        MID,
        _("Breathe out longer than in, about six breaths a minute. The breathing exercise sets the pace."),
        False,
    ),
    "muscles": (
        _("Tense and release"),
        MID,
        _(
            "Tense a group of muscles for a few seconds while breathing in, let go "
            "while breathing out; go through the body."
        ),
        False,
    ),
    "grounding": (
        _("5-4-3-2-1"),
        MID,
        _(
            "Name five things you see, four you hear, three you feel, two you smell, "
            "one you taste: brings attention back to the present."
        ),
        False,
    ),
    "distract": (
        _("Distract"),
        MID,
        _("Do something completely different that takes your attention: count, puzzle, call someone, clean up."),
        False,
    ),
    "opposite": (
        _("Act opposite"),
        LOW,
        _(
            "Notice what the feeling pushes you to do, and if that does not help you, "
            "do the opposite: approach instead of withdrawing, speak gently instead of "
            "attacking."
        ),
        False,
    ),
    "basics": (
        _("Look after the basics"),
        LOW,
        _("Regular meals and sleep, movement, little alcohol: a body that is looked after reacts less strongly."),
        False,
    ),
    "observe": (
        _("Observe mindfully"),
        LOW,
        _("Observe and describe what is happening right now, in you and around you, without judging it."),
        False,
    ),
    "pleasant": (_("Something pleasant"), LOW, _("Do something small that you enjoy, on purpose."), False),
}


def defaults() -> list[dict]:
    return [{"key": key, "zone": zone} for key, (_n, zone, _t, _c) in CATALOGUE.items()]


def seal_name(name: str, *, subject_id, key: str) -> dict:
    """An own skill's name, encrypted (DA-14): skills for tension and crisis say a lot about a person."""
    from core import notes

    return notes.encrypt({"text": name}, subject_id=subject_id, ref=f"skill-{key}")


def name_of(skill: dict, subject_id) -> str:
    """The name of an own skill: encrypted, or plain text from before 2026-12-08."""
    from core import notes

    name = skill.get("name")
    if notes.is_box(name):
        try:
            return notes.decrypt(name, subject_id=subject_id, ref=f"skill-{skill.get('key')}").get("text", "")
        except Exception:  # noqa: BLE001
            return ""
    return name or ""


def seal_old_names(subject_id) -> bool:
    """core.seal: encrypt names of own skills stored in plain text before 2026-12-08."""
    from .models import MindSettings

    stored = MindSettings.objects.filter(subject_id=subject_id).first()
    if stored is None or not any(isinstance(s.get("name"), str) and s.get("name") for s in stored.skills):
        return False
    stored.skills = [
        {**s, "name": seal_name(s["name"], subject_id=subject_id, key=s.get("key", ""))}
        if isinstance(s.get("name"), str) and s.get("name")
        else s
        for s in stored.skills
    ]
    stored.save(update_fields=["skills"])
    return True


def named(skills: list, subject_id=None) -> list[dict]:
    """The person's skills with name, text and caution (own ones only have a
    name); ``kit``: in the person's skills kit."""
    found = []
    skills = [{**s, "name": name_of(s, subject_id)} if s.get("name") else s for s in skills]
    for skill in skills:
        known = CATALOGUE.get(skill.get("key"))
        if known:
            found.append(
                {
                    "key": skill["key"],
                    "zone": skill.get("zone", known[1]),
                    "name": known[0],
                    "text": known[2],
                    "caution": known[3],
                    "own": False,
                    "kit": bool(skill.get("kit")),
                }
            )
        elif skill.get("name"):
            found.append(
                {
                    "key": skill["key"],
                    "zone": skill.get("zone", MID),
                    "name": skill["name"],
                    "text": "",
                    "caution": False,
                    "own": True,
                    "kit": bool(skill.get("kit")),
                }
            )
    return found


# --- The skills kit, built from experience (request, 2026-12-04 ---------------------------------------
#
# In skills training the "Notfallkoffer" (emergency kit) is the person's own,
# small collection of the skills that work for them, by level of tension. It
# grows from experience: the diary already asks which skills were used and
# whether they helped (no, somewhat, clearly). kindly counts that per skill and
# suggests what to put in and what to take out; the person decides. When
# several skills were used together, each gets the rating: an approximation
# that is said on the page.

SUGGEST_MIN_USES = 2  # helped at least this often before kindly suggests it for the kit
SUGGEST_MIN_SCORE = 0.5  # mean of the ratings: not 0, somewhat 0.5, clearly 1
RARELY_MIN_USES = 3
RARELY_MAX_SCORE = 0.25
HELP_SCORE = {0: 0.0, 1: 0.5, 2: 1.0}


def experience(entries: list[dict], limits: dict) -> dict:
    """Per skill key: how often used, how often rated and how, and at which
    levels of tension (from the tension noted in the same entry)."""
    found: dict = {}
    for entry in entries:
        if not entry.get("skills"):
            continue
        tension = next((a.get("value") for a in entry.get("answers", []) if a.get("q") == "tension.tension"), None)
        for key in set(entry["skills"]):
            e = found.setdefault(
                key, {"used": 0, "rated": 0, "clearly": 0, "somewhat": 0, "not": 0, "score": None, "zones": {}}
            )
            e["used"] += 1
            helped = entry.get("helped")
            if helped in HELP_SCORE:
                e["rated"] += 1
                e[{0: "not", 1: "somewhat", 2: "clearly"}[helped]] += 1
            if isinstance(tension, (int, float)):
                zone = zone_of(int(tension), limits)
                e["zones"][zone] = e["zones"].get(zone, 0) + 1
    for e in found.values():
        if e["rated"]:
            e["score"] = (e["clearly"] + 0.5 * e["somewhat"]) / e["rated"]
        e["zone"] = max(e["zones"], key=e["zones"].get) if e["zones"] else None
    return found


def suggestions(mine: list[dict], seen: dict) -> tuple[list[dict], list[dict]]:
    """(skills to put into the kit, skills in the kit that rarely help)."""
    put_in, rarely = [], []
    for skill in mine:
        e = seen.get(skill["key"])
        if not e or e["score"] is None:
            continue
        if not skill["kit"] and e["clearly"] + e["somewhat"] >= SUGGEST_MIN_USES and e["score"] >= SUGGEST_MIN_SCORE:
            put_in.append(skill)
        elif skill["kit"] and e["rated"] >= RARELY_MIN_USES and e["score"] <= RARELY_MAX_SCORE:
            rarely.append(skill)
    put_in.sort(key=lambda s: -seen[s["key"]]["score"])
    return put_in, rarely


def zone_of(tension: int, limits: dict) -> str:
    limits = {**DEFAULT_LIMITS, **(limits or {})}
    if tension >= limits["high"]:
        return HIGH
    return MID if tension >= limits["mid"] else LOW
