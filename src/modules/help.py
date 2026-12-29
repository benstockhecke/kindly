"""
The help of the page in the head (request, 2026-12-12: "Der Hilfebutton soll eine Hilfe zu der aktuell geöffneten Seite
öffnen … ganz grob, kurze Erläuterungen"): one short text per place and tab of the navigation (ADR-0167), found the
same way the navigation marks the page. A page without its own text gets the general one.
"""

from __future__ import annotations

from django.utils.translation import gettext_lazy as _

HELP = {
    "today": _(
        "What is due today and your most important values against your usual range. Under “Arrange page” you "
        "choose widgets, move them and change their size."
    ),
    "themes": _(
        "One page per situation you chose, with what goes with it: short entries, values and exercises. You switch "
        "topics on or off in the settings under “Modules and packages”."
    ),
    "data.measured": _(
        "Everything your devices and apps deliver and what you measure yourself: the overview first, then sleep, "
        "training, nutrition and more. A value opens its course."
    ),
    "data.entries": _(
        "Your diary, the weekly card, questionnaires and all your own entries, by day. New entries go through "
        "“+ Enter”."
    ),
    "insights.analyses": _(
        "What %(brand)s finds in your data: connections, trends, patterns and your usual range. Observations about "
        "you, no diagnoses: a connection shows what came together, not what causes what."
    ),
    "insights.experiments": _("You try something for a while; afterwards %(brand)s compares it with the time before."),
    "plan.week": _("Your calendar with appointments, tasks and reminders; appointments from connected calendars too."),
    "plan.tasks": _("What you plan or what someone gave you to do: tick off, move, pause."),
    "plan.goals": _("Where you want to get, with a target value and the course so far."),
    "plan.reminders": _("When %(brand)s reminds you of what: by email or on the page “Today”."),
    "meds.meds": _(
        "Your medications with their plan. Under “Today” you tick off what you took; side effects are noted with "
        "the medication."
    ),
    "meds.supplements": _("Supplements, like medications but in a list of their own."),
    "records.documents": _("Findings, letters and reports as files."),
    "records.visit": _("A summary for your next appointment, to print or to show."),
    "records.emergency": _("The most important details for an emergency."),
    "people.overview": _("Who may see your data, your address book and who shared something with you."),
    "people.contacts": _("Doctors, practices and others with their contact details."),
    "people.sharing": _("Whom you show which areas, and for how long. You can end every share at any time."),
    "people.received": _("What others shared with you."),
    "messages": _("Conversations with people you shared something with. Not for emergencies: an answer can take days."),
    "settings": _(
        "Your profile and how %(brand)s addresses you, which modules are on, which data sources are connected, "
        "security and your data. Choose the area on the left."
    ),
    "entry": _(
        "Everything you note by hand. On top what you noted most often lately; a tick shows what is there today."
    ),
}
GENERAL = _("This page has no help of its own yet. Questions and errors: “Report a bug” at the top.")


def help_for(place, tab, entry: bool) -> dict:
    """{"title", "text"} for the page: its tab's text, else its place's, else the general one."""
    from django.utils.translation import gettext as plain

    from core.brand import name

    if entry:
        key, title = "entry", plain("Enter")
    elif place is None:
        key, title = "", ""
    else:
        key = f"{place.key}.{tab.key}" if tab is not None and f"{place.key}.{tab.key}" in HELP else place.key
        title = str(tab.label) if tab is not None and key.endswith(f".{tab.key}") else str(place.label)
    text = HELP.get(key, GENERAL)
    return {"title": title, "text": str(text).replace("%(brand)s", name())}
