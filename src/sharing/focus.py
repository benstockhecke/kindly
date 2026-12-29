"""
A professional's own focus (ADR-0036).

A professional composes the values they want to look at first, in order,
each with a reason. That is a request: the sharing person sees every value
with its reason and which areas it would open, keeps what they agree to,
and only then it becomes the share's focus. A value outside the shared
areas needs a reason, because approving it opens its whole area.
"""

from __future__ import annotations

from .domains import DOMAINS
from .models import MAX_FOCUS, MAX_REASON


def concepts() -> dict:
    """code -> Concept, the quantities a focus may name."""
    from health.models import Concept

    return {c.code: c for c in Concept.objects.filter(kind="quantity")}


def area(concept) -> str:
    """The area approving this value opens (its main area)."""
    from health.priority import area_of

    found = area_of(concept)
    return found if found in DOMAINS else next((d for d in concept.domains or [] if d in DOMAINS), "")


def covered(concept, share) -> bool:
    """Whether the share already shows this value (the database's rule,
    ``Share.shows``)."""
    return share.shows(concept)


def choices(known: dict, share=None, exclude=()) -> list[tuple[str, list[tuple[str, str, bool]]]]:
    """The values to choose from, grouped by area, for a select with groups: (group label, [(code, name, opens)]).
    With a share, the group label says when its area is not shared yet, and each value whether choosing it opens
    a new area and so needs a reason (AP7: before, one learnt that only from the error after sending)."""
    from django.utils.translation import gettext as _

    groups: dict[str, list] = {}
    for code, concept in known.items():
        if code in exclude:
            continue
        opens = share is not None and not covered(concept, share)
        groups.setdefault(area(concept), []).append((code, concept.name, opens))
    found = []
    for key, values in sorted(groups.items(), key=lambda g: str(DOMAINS.get(g[0], g[0]))):
        label = str(DOMAINS.get(key, key))
        if share is not None and key not in share.domains:
            label = _("%(area)s – not shared: opens the area, reason needed") % {"area": label}
        found.append((label, sorted(values, key=lambda v: v[1].lower())))
    return found


def clean(rows, known: dict, share) -> tuple[list[dict], list[str]]:
    """``rows``: [(code, reason)] as entered. Returns the focus (known codes,
    each once, at most MAX_FOCUS, reasons trimmed) and the errors: a value
    outside the shared areas without a reason."""
    from django.utils.translation import gettext as _

    focus, errors, seen = [], [], set()
    for code, reason in rows:
        code, reason = (code or "").strip(), " ".join((reason or "").split())[:MAX_REASON]
        if not code or code in seen or code not in known:
            continue
        seen.add(code)
        if not reason and not covered(known[code], share):
            errors.append(_("%(value)s is not shared yet: please say why you need it.") % {"value": known[code].name})
        focus.append({"code": code, "reason": reason})
    if not focus:
        errors.append(_("Choose at least one value."))
    return focus[:MAX_FOCUS], errors


def describe(focus: list[dict], known: dict, share) -> list[dict]:
    """The rows the sharing person decides on: value, reason, and what
    approving it would change: open a new area (``opens``; whole by
    default, or only this value) or add the value to an area that is
    limited to chosen values (``adds``)."""
    rows = []
    for entry in focus:
        concept = known.get(entry.get("code"))
        if concept is None:
            continue
        main = area(concept)
        shown = covered(concept, share)
        opens = "" if shown or main in share.domains else main
        adds = "" if shown or opens else main
        rows.append(
            {
                "code": entry["code"],
                "name": concept.name,
                "reason": entry.get("reason", ""),
                "area": DOMAINS.get(main, ""),
                "opens": opens,
                "opens_label": DOMAINS.get(opens, ""),
                "adds": adds,
            }
        )
    return rows


def approve(share, focus: list[dict], keep: set, known: dict, only: set = frozenset()) -> list[str]:
    """Apply the kept values to the share: the focus in the asked order, and
    what they need. A new area is shared whole unless every kept value of it
    is marked ``only`` (then just those values); a value of an area limited
    to chosen values is added to them. Returns the newly opened areas."""
    kept = [e for e in focus if e.get("code") in keep and e.get("code") in known]
    domains, limited, values = list(share.domains), list(share.limited_domains), set(share.only_values)
    new_areas: dict[str, list] = {}
    for entry in kept:
        concept = known[entry["code"]]
        if covered(concept, share):
            continue
        main = area(concept)
        if not main:
            continue
        if main in domains:  # limited area: add the value
            values.add(concept.code)
        else:
            new_areas.setdefault(main, []).append(concept.code)
    for main, codes in new_areas.items():
        domains.append(main)
        if all(c in only for c in codes):
            limited.append(main)
            values |= set(codes)
    share.focus = kept
    share.domains, share.limited_domains, share.only_values = sorted(domains), sorted(limited), sorted(values)
    return list(new_areas)
