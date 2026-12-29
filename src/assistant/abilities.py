"""
What the assistant knows about itself and about kindly (ADR-0181; request, 2026-12-14: "vollumfänglich über (seine) und
die Fähigkeiten von kindly, sowie die aktiven Themen, Funktionen und Datenquellen sowie Integrationen informiert,
sofern Information freigegeben").

Two texts:

* ``general()``: the same for everybody and every turn (so the provider caches it): what the assistant can and
  cannot do, and the map of kindly: places, settings, every topic, function and data source there is.
* ``of_person()``: what this person switched on: topics, functions, connected sources, the assistant's own settings.
  That someone uses a function says something about their health (which is why these settings live with the health
  data, ADR-0116), so a function is named only when the person allows the assistant its area (``NEEDS``); the others
  are only counted.

Everything comes from the registers the pages use (core.modules, sources.registry, modules.nav), never from a list
kept by hand; ``NEEDS`` is the one exception: a test asks for an entry for every function of this project's code,
and one from a definition file without an entry is only counted.
"""

from __future__ import annotations

from django.utils import translation

ALWAYS = None  # says nothing about the person's health: named for everybody
NEVER: frozenset = frozenset()  # no area of the assistant covers it
# Function (module) -> the areas of the assistant, one of which the person must allow for it to be named.
NEEDS: dict[str, frozenset | None] = {
    "diary": frozenset({"mind", "notes"}),
    "skills": frozenset({"mind"}),
    "activities": frozenset({"mind"}),
    "crisis": frozenset({"mind"}),
    "early": frozenset({"mind"}),
    "questionnaires": frozenset({"mind"}),
    "stress": frozenset({"stress", "mind"}),
    "mindfulness": frozenset({"mind"}),
    "pain": frozenset({"body"}),
    "headache": frozenset({"body"}),
    "illness": frozenset({"body", "vitals"}),
    "energy": frozenset({"vitals", "mind"}),
    "glucose": frozenset({"vitals", "lab"}),
    "cycle": frozenset({"women"}),
    "fertility": frozenset({"women"}),
    "pregnancy": frozenset({"women"}),
    "postpartum": frozenset({"women"}),
    "menopause": frozenset({"women"}),
    "bloodpressure": frozenset({"vitals"}),
    "men": frozenset({"men"}),
    "sexuality": frozenset({"men"}),
    "checkups": ALWAYS,
    "meds": frozenset({"meds"}),
    "plan": ALWAYS,
    "lab": frozenset({"lab"}),
    "visit": ALWAYS,
    "emergency": ALWAYS,
    "sleep": frozenset({"sleep"}),
    "cpap": frozenset({"breathing"}),
    "sleepcare": frozenset({"sleep"}),
    "training": frozenset({"training"}),
    "nutrition": frozenset({"nutrition"}),
    "habits": frozenset({"habits"}),
    "goals": ALWAYS,
    "analysis": ALWAYS,
    "focus": frozenset({"mind", "stress"}),
    "shifts": frozenset({"stress", "sleep"}),
    "alcohol": NEVER,
    "smokefree": NEVER,
    "recovery": NEVER,
    "tinnitus": frozenset({"body"}),
}
# Sources whose area is not one of data domains: the calendars and the task services.
SOURCE_NEEDS = {
    "gcal": frozenset({"calendar"}),
    "outlook": frozenset({"calendar"}),
    "gcal_write": frozenset({"calendar"}),
    "outlook_write": frozenset({"calendar"}),
    "clickup": frozenset({"tasks"}),
    "todoist": frozenset({"tasks"}),
}

OWN = """What you can do in kindly and what not. Say it plainly when asked; never claim an ability you do not have.
- Read: the person's data of the areas they allowed, with your tools; kindly's own analyses; your memory; what \
their start page shows (given below when there is a picture of it).
- Offer, for the person to confirm with a tap (you never do it yourself): a value to enter, a task in their task \
service, a habit in Habitify, an appointment in their calendar.
- With the morning analysis: name the appointment of today a recommendation would leave out, with the way there \
and back; kindly then shows a button to remove them from the calendar, and asks the person before deleting (only \
Outlook through the Microsoft account; you never delete anything yourself).
- Ask one question with answers to tap, and fill your own widget on the start page.
- Look things up: kindly's shared knowledge first, then the researcher with general questions only.
- Outside the chat kindly runs you in two more ways, each only if the person switched it on in the assistant \
settings: the morning analysis (recommendations for today, this week and in general, shown in the widget \
"Recommendations"; at most 3 a day, the person can start one by hand there) and one short remark a day on the \
start page. The morning analysis is you with everything you have here: the same areas, memory and this conversation \
(ADR-0185). The daily remark sees only everyday areas (movement, sleep, training, nutrition, body, habits, weather), \
never vitals, breathing therapy, mood, medications or laboratory values.
- You cannot: change any setting; switch topics, functions, data sources or your own data areas on or off; connect \
a source; enter, change or delete data; set reminders; arrange the start page (apart from your own widget); write \
to other people; see anything of an area the person did not allow you; see the task titles of the tasks widget. \
You do not write first, except the daily remark. For each of these, tell the person where they do it themselves: \
the map of kindly below names the page.
- What is kept: the chat for 90 days; your memory until the person deletes it (they read and change it in the \
assistant settings); the picture of the start page for 3 days. At most 300 messages a day.
- What you get with each answer is condensed so that an answer stays affordable: of the chat the last messages word \
for word and a summary of what lay before them; of your memory the entries of the last 14 days and those the person \
worded or pinned word for word, the older ones as one profile. The older entries are all still there: look them up \
with search_memory when the profile is too short for the question.
- You run with the person's own API key at the provider they chose; nothing is sent before they agreed, and they \
can take the key or the consent back in the assistant settings.
- When the person asks what kindly can do, answer from the map below. When something they want exists in kindly \
but is not switched on for them, say so and where to switch it on; when kindly cannot do it, say that."""


def _short(text, most: int = 170) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= most else text[: most - 1].rstrip() + "…"


def general(language: str = "de") -> str:
    """What the assistant can do, and the map of kindly; the same for everybody."""
    from core.contributions import kindly_map
    from core.modules import MODULES
    from sources.registry import all_adapters

    with translation.override("de" if language.startswith("de") else language):
        found = kindly_map()
        lines = [OWN, "", "The map of kindly (names as the person sees them, addresses in brackets):"]
        lines += found["places"]
        lines += [
            "",
            "Topics a person can switch on (Settings, “Modules and packages”); a topic brings its functions and "
            "gets a page of its own under “My topics”:",
        ]
        lines += [f"- {name}: {_short(description)}" for _key, name, description, _modules in found["topics"]]
        lines += ["", "Functions (modules), each switched on with a topic or on its own:"]
        lines += [f"- {m.name}: {_short(m.description)}" for m in MODULES.values()]
        lines += [
            "",
            "Data sources and integrations a person can connect (Settings, “Data sources”); besides them the person "
            "enters anything by hand (“Enter”):",
        ]
        lines += [f"- {a.label}: {_short(a.summary)}" for a in all_adapters() if a.listed and a.configured()]
    return "\n".join(lines)


def _named(needs, areas: set) -> bool:
    return needs is ALWAYS or bool(needs & areas)


def of_person(subject_id, settings_row, areas, language: str = "de") -> str:
    """What this person uses, as far as they allow the assistant to know it."""
    from core import profile
    from core.contributions import kindly_map
    from core.modules import DEFAULT, MODULES
    from sources.models import SourceConnection
    from sources.registry import all_adapters

    from . import morning
    from .data import AREAS, domains_of

    areas = set(areas)
    domains = domains_of(areas)
    with translation.override("de" if language.startswith("de") else language):
        mine = profile.load(subject_id)
        on = [k for k in (mine.modules or DEFAULT) if k in MODULES]
        shown = [k for k in on if _named(NEEDS.get(k, NEVER), areas)]
        lines = ["What this person uses in kindly (as far as they allow you to know it):"]
        topics = {key: (name, modules) for key, name, _d, modules in kindly_map()["topics"]}
        packages = [k for k in (mine.packages or []) if k in topics]
        # a topic says more than its functions ("depression"): named only when every function it brings may be named
        named = [k for k in packages if all(_named(NEEDS.get(m, NEVER), areas) for m in topics[k][1])]
        lines.append(
            "- Topics switched on: "
            + (", ".join(topics[k][0] for k in named) or "none you may know of")
            + (f"; {len(packages) - len(named)} more in areas not allowed to you" if len(packages) > len(named) else "")
            + "."
        )
        lines.append(
            "- Functions switched on: "
            + (", ".join(str(MODULES[k].name) for k in shown) or "none you may know of")
            + (f"; {len(on) - len(shown)} more in areas not allowed to you" if len(on) > len(shown) else "")
            + "."
        )
        adapters = {a.source: a for a in all_adapters()}
        connected, hidden = [], 0
        for row in SourceConnection.objects.filter(subject_id=subject_id).order_by("source"):
            adapter = adapters.get(row.source)
            if adapter is None or not adapter.listed:
                continue
            brings = {d for t in adapter.data_types.values() for d in (t.domains or ())}
            needs = SOURCE_NEEDS.get(row.source)
            if (needs & areas) if needs is not None else (brings & domains):
                connected.append(f"{adapter.label} ({row.get_status_display()})")
            else:
                hidden += 1
        lines.append(
            "- Data sources and integrations connected: "
            + (", ".join(connected) or "none you may know of")
            + (f"; {hidden} more in areas not allowed to you" if hidden else "")
            + "."
        )
        off = [str(a.name) for key, a in AREAS.items() if key not in areas]
        lines.append(
            "- Your data areas that are off (the person can switch them on in the assistant settings): "
            + (", ".join(off) or "none")
            + "."
        )
        config = morning.config(settings_row)
        lines.append(
            "- Morning analysis: "
            + (
                (
                    "on, "
                    + ("after waking up" if config["when"] == morning.WAKE else f"at {config['time']}")
                    + ", for: "
                    + ", ".join(config["horizons"])
                )
                if config["on"]
                else "off"
            )
            + ". Daily remark on the start page: "
            + ("on" if settings_row is not None and settings_row.proactive else "off")
            + "."
        )
    return "\n".join(lines)
