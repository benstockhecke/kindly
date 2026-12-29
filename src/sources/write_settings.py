"""
The person's settings for what kindly writes into a service (ADR-0170): where tasks, habits and appointments go and
how they are made there (priority, label, reminder, time of day). Each adapter names its fields
(``write_fields``); the values live in ``SourceConnection.options["write"]`` and are checked here, so the web, the
API and the worker read the same thing. The project or list of the task services stays in ``options["target"]``
(ADR-0091, sources.todo) and is shown on the same form.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from django.utils.translation import gettext_lazy as _

KEY = "write"
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
TEXT = re.compile(r"^[\w .\-äöüÄÖÜß]{1,40}$")
# a word set before the titles of kindly's calendar entries, e.g. "kindly:" (request, 2026-12-17
PREFIX = re.compile(r"^[\w .:#\-\[\]()|·]{1,20}$")
WORDS = re.compile(r"^[\w .:#\-\[\]()|·,;]{1,200}$")  # a list of beginnings of titles, by comma
NOTE_MOST = 1000  # a description in the person's own words, e.g. how a shared calendar is used


@dataclass(frozen=True)
class Field:
    """One setting. ``kind``: "choice" (one of ``choices``), "multi" (any of ``choices``, a list), "time" (HH:MM or
    empty), "text" (a short word or empty), "note" (a few sentences or empty), "check" (true or false). ``choices``: fixed (value, label) pairs, or a function of the connection
    for names synced from the service (lists, calendars, areas); a third part names the value of the field
    ``parent`` the choice belongs to (ClickUp: workspace, space, folder, list; Todoist: project, section), so the
    page offers only the choices under what is chosen above. ``target``: the value is the place for tasks
    (``options["target"]``, ADR-0091, sources.todo) rather than a setting of its own."""

    key: str
    label: str
    kind: str = "choice"
    choices: tuple | Callable = ()
    default: object = ""
    help: str = ""
    extra: dict = field(default_factory=dict)
    parent: str = ""
    target: bool = False

    def options(self, conn) -> list[tuple[str, str, str]]:
        found = self.choices(conn) if callable(self.choices) else self.choices
        return [(str(c[0]), str(c[1]), str(c[2]) if len(c) > 2 else "") for c in found]


def priorities(high_first: tuple[str, str, str, str]) -> tuple:
    """Four priorities, as the service numbers them (Todoist: 4 urgent; ClickUp: 1 urgent)."""
    urgent, high, normal, low = high_first
    return (
        ("", _("As the service sets it")),
        (urgent, _("Urgent")),
        (high, _("High")),
        (normal, _("Normal")),
        (low, _("Low")),
    )


REMINDERS = (
    ("", _("No reminder")),
    ("0", _("At the time")),
    ("15", _("15 minutes before")),
    ("30", _("30 minutes before")),
    ("60", _("1 hour before")),
    ("1440", _("1 day before")),
)


def prefix_field() -> Field:
    """The prefix of kindly's calendar entries (request, 2026-12-17: shown before each title, and how kindly tells its
    own entries from appointments when it reads the calendars again (planner.external). Empty: no prefix; kindly
    then knows its entries by the ids it keeps of what it wrote."""
    from django.conf import settings

    return Field(
        "prefix",
        _("Prefix for the entries"),
        "text",
        default=f"{settings.KINDLY_BRAND_NAME}:",
        help=_(
            'Set before each title, e.g. "%(brand)s: Walk". Appointments whose title begins with it count as '
            "%(brand)s's own entries. Empty: no prefix; %(brand)s then knows its entries by their ids."
        ),
        extra={"prefix": True},
    )


def fields(adapter) -> tuple[Field, ...]:
    return tuple(getattr(adapter, "write_fields", ()) or ())


def values(conn, adapter=None) -> dict:
    """The person's settings with the defaults for what they have not set; a stored value that is no longer
    possible (a list deleted there) falls back to the default."""
    from . import registry

    adapter = adapter or registry.get(conn.source)
    stored = (conn.options or {}).get(KEY) or {}
    found, given = {}, {}
    for f in fields(adapter):
        value = ((conn.options or {}).get("target") or "") if f.target else stored.get(f.key, f.default)
        given[f.key] = value
        found[f.key] = value if _valid(f, value, conn) else f.default
    for f in fields(adapter):  # a choice under another one that is no longer chosen above (a section of another
        if f.parent and found[f.key] and given.get(f.parent):  # project) falls back
            under = {c[0]: c[2] for c in f.options(conn)}
            if under.get(found[f.key]) != found.get(f.parent):
                found[f.key] = f.default
    return found


def _valid(f: Field, value, conn) -> bool:
    if f.kind == "check":
        return isinstance(value, bool)
    if f.kind == "multi":
        return isinstance(value, list) and set(value) <= {c[0] for c in f.options(conn)}
    if not isinstance(value, str):
        return False
    if value == "":
        return True
    if f.kind == "time":
        return bool(TIME.match(value))
    if f.kind == "note":
        return len(value) <= NOTE_MOST and all(c.isprintable() or c == "\n" for c in value)
    if f.kind == "text":
        return bool((PREFIX if f.extra.get("prefix") else WORDS if f.extra.get("words") else TEXT).match(value))
    return value in {c[0] for c in f.options(conn)}


def store(conn, data: dict, adapter=None) -> list[str]:
    """Check and keep the settings; returns the labels of the fields with a value that is not possible (then
    nothing is kept)."""
    from . import registry

    adapter = adapter or registry.get(conn.source)
    wrong, kept = [], {}
    for f in fields(adapter):
        if f.key not in data:
            continue
        value = data[f.key]
        if f.kind == "check":
            value = value in (True, "true", "on", "1")
        elif f.kind == "multi":
            value = [str(v) for v in dict.fromkeys(value)] if isinstance(value, list) else []
        elif value is None:
            value = ""
        else:
            value = str(value).strip()
        if _valid(f, value, conn):
            kept[f.key] = value
        else:
            wrong.append(str(f.label))
    if wrong:
        return wrong
    targets = [f.key for f in fields(adapter) if f.target and f.key in kept]
    options = dict(conn.options or {})
    for key in targets:  # the place for tasks keeps its own key (sources.todo)
        options["target"] = kept.pop(key) or None
    conn.options = {**options, KEY: {**(options.get(KEY) or {}), **kept}}
    conn.save(update_fields=["options", "updated_at"])
    if hasattr(adapter, "settings_saved"):  # e.g. Outlook: reading on or off, write again (ADR-0170)
        adapter.settings_saved(conn)
    return []


def form(conn, adapter=None) -> list[dict]:
    """The fields as the page shows them: label, kind, the value now, the choices."""
    from . import registry

    adapter = adapter or registry.get(conn.source)
    now = values(conn, adapter)
    return [
        {
            "key": f.key,
            "label": str(f.label),
            "kind": f.kind,
            "help": str(f.help),
            "value": now[f.key],
            "parent": f.parent,
            "choices": [{"value": v, "label": label, "parent": up} for v, label, up in f.options(conn)]
            if f.kind in ("choice", "multi")
            else [],
        }
        for f in fields(adapter)
    ]
