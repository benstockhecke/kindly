"""
Which calendars the assistant may read and write (request, 2026-12-16: "Ich will einstellen können in welchem Kalender
er lesen und in welchem schreiben darf. Der Assistent hat aber maximal die Berechtigung die Kindly hat.").

kindly's own rights are the ceiling (planner.external, sources.calendar_write):

* read: each calendar kindly reads, a calendar read as a link (Google, Outlook iCal) as a whole, through the
  Microsoft account each calendar by its name;
* write: new entries go into kindly's calendar (planner entries, mirrored into the calendar chosen for kindly,
  key "kindly"); appointments can be deleted only in Outlook calendars kindly may change (planner.external.remove).

The person ticks per calendar in the assistant's settings; what is not ticked, or what kindly itself can no longer
do, the assistant cannot. Nothing ticked: no calendar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

OWN = "kindly"  # kindly's calendar: where new entries go


@dataclass
class Rights:
    read: set[str] = field(default_factory=set)
    write: set[str] = field(default_factory=set)
    names: dict[str, str] = field(default_factory=dict)  # key -> name, for what the assistant is told

    def may_read(self, key: str) -> bool:
        return key in self.read

    def may_write(self, key: str) -> bool:
        return key in self.write


def own_name(subject_id) -> str:
    """The name of the calendar kindly's entries go to: the one chosen at Outlook, else kindly's own."""
    from django.conf import settings

    from sources import registry, write_settings
    from sources.calendar_write import writers

    for conn in writers(subject_id):
        if conn.source != "outlook_write":
            continue
        chosen = write_settings.values(conn, registry.get(conn.source)).get("calendar") or ""
        for c in (conn.options or {}).get("calendars") or []:
            if isinstance(c, list) and len(c) >= 2 and str(c[0]) == chosen and chosen:
                return str(c[1])
    return str(settings.KINDLY_BRAND_NAME)


def known(subject_id) -> list[dict]:
    """The calendars kindly itself can read or write, each {"key", "name", "read", "write"}: the ceiling."""
    from django.utils import timezone

    from planner import external

    labels = external.connected_sources(subject_id)
    gone, deletable = external._removal(subject_id)
    found: dict[str, dict] = {}
    for source, label in labels.items():
        if source != "outlook_write":
            found[source] = {"key": source, "name": str(label), "read": True, "write": False}
    if "outlook_write" in labels:
        names = external._read_calendars(subject_id)
        if names is None:  # none ticked at Outlook: the calendars seen in what was read
            today = timezone.localdate()
            names = {
                a["calendar"]
                for a in external.appointments(subject_id, today - timedelta(days=31), today + timedelta(days=62))
                if a["source"] == "outlook_write" and a["calendar"]
            }
        for name in sorted(names):
            key = external.calendar_key("outlook_write", name)
            found[key] = {"key": key, "name": name, "read": True, "write": name in deletable}
    # kindly's own entries come from its plan, not from reading the calendar there (request, 2026-12-17
    found[OWN] = {"key": OWN, "name": own_name(subject_id), "read": True, "write": True}
    return sorted(found.values(), key=lambda c: (c["key"] != OWN, c["name"].lower()))


def rights(subject_id, chosen: dict | None) -> Rights:
    """What the person allowed, within what kindly can."""
    chosen = chosen if isinstance(chosen, dict) else {}
    wanted_read = {str(k) for k in chosen.get("read") or []}
    wanted_write = {str(k) for k in chosen.get("write") or []}
    found = Rights()
    for c in known(subject_id):
        found.names[c["key"]] = c["name"]
        # what it may add to kindly's calendar it may also see there (request, 2026-12-17
        if c["read"] and (c["key"] in wanted_read or (c["key"] == OWN and OWN in wanted_write)):
            found.read.add(c["key"])
        if c["write"] and c["key"] in wanted_write:
            found.write.add(c["key"])
    return found


def of_person(subject_id) -> Rights:
    from .models import AssistantSettings

    row = AssistantSettings.objects.filter(subject_id=subject_id).values_list("calendars", flat=True).first()
    return rights(subject_id, row or {})
