"""
Known events of a person for before/after comparisons (ADR-0165, question kind "before and after").

An event is a day fixed before the data are looked at: a medication started or stopped, a therapy started, the day
of stopping smoking. Apps above the analysis add their own (core.contributions, ADR-0098) with two functions:
``events(subject_id)`` -> [(day, kind, key)] (run by the worker, plain fields only, never a sealed name) and
``label(subject_id, kind, key)`` -> str (run by the web process for the page).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from core.contributions import Contributions

event_sources = Contributions("known events of a person for before/after comparisons (ADR-0165)")

THERAPY = "obs:kindly:cpap.usage"
SMOKING_STOP = "obs:kindly:smoking.stop"


@dataclass(frozen=True)
class Event:
    day: date
    kind: str  # "therapy_start", "smoke_stop", or what an app adds ("med_start", "med_end")
    key: str  # the app's reference (a medication's uid); empty for the built-in ones
    source: str = ""  # the key under which the app added its events


def known(subject_id, frame) -> list[Event]:
    """The events in the person's data (``frame``: the daily matrix) and from the apps, by day."""
    found = []
    if THERAPY in frame:
        used = frame[THERAPY][frame[THERAPY] > 0]
        if len(used):
            found.append(Event(used.index[0].date(), "therapy_start", ""))
    if SMOKING_STOP in frame:
        stopped = frame[SMOKING_STOP][frame[SMOKING_STOP] > 0]
        if len(stopped):
            found.append(Event(stopped.index[-1].date(), "smoke_stop", ""))
    for name, source in event_sources.items():
        for day, kind, key in source.events(subject_id):
            found.append(Event(day, kind, str(key), name))
    return sorted(set(found), key=lambda e: (e.day, e.kind, e.key))


def label(subject_id, event: dict) -> str:
    """What the page calls an event (stored as a dict in the result)."""
    from django.utils.translation import gettext as _

    if event["kind"] == "therapy_start":
        return _("Start of the CPAP therapy")
    if event["kind"] == "smoke_stop":
        return _("Stopped smoking")
    source = event_sources.get(event.get("source", ""))
    if source is None:
        return event["kind"]
    return source.label(subject_id, event["kind"], event["key"])
