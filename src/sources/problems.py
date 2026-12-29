"""
Fetch problems as the person reads them (ADR-0029): what went wrong, since
when, which data types, what kindly does next and what the person can do.

Only the current problems count: a successful fetch clears a data type's
error (sync.Job.succeed), so an error shown here always belongs to the last
attempt. Data types with the same error are shown together, so a broken key
is one message, not one per data type.
"""

from __future__ import annotations

from django.utils.translation import gettext_lazy as _

# What the person can do, per kind of error (SourceError.kind).
HINTS = {
    "auth": _(
        "%(brand)s pauses fetching until the sign-in works again. Store a new key, or your current user name and "
        "password, here with “Change key”; the data fetched so far stays. If the source blocked your "
        "account, only the source can lift that."
    ),
    "account": _(
        "The key belongs to a different account than before. Store the key of the original account, or "
        "remove the source and connect it anew."
    ),
    "rate": _("The source asks %(brand)s to wait. %(brand)s tries again by itself; you need not do anything."),
    "temporary": _(
        "The source has a temporary problem. %(brand)s tries again by itself, at growing intervals; you "
        "need not do anything."
    ),
    "invalid": _(
        "The source answered with something %(brand)s cannot use. %(brand)s keeps trying; if the error stays "
        "for more than a day, the source has probably changed and %(brand)s needs an adjustment."
    ),
    "internal": _("An error in %(brand)s itself. %(brand)s keeps trying; if it stays, %(brand)s needs a fix."),
}


def current(states: list[dict], conn=None) -> list[dict]:
    """``states``: [{"state": SyncState, "label": str}]. Returns one entry
    per distinct error: message, kind, hint, detail, data types (or all),
    the last success before it, the attempts and the next try.

    A connection that needs attention (key rejected, other account) is one
    problem for all data types: kindly stops fetching until it is solved."""
    from .models import SourceConnection

    if conn is not None and conn.status == SourceConnection.Status.NEEDS_ATTENTION:
        same = [i["state"] for i in states if i["state"].last_error == conn.status_detail]
        successes = [s.last_success_at for s in (i["state"] for i in states) if s.last_success_at]
        kind = same[0].last_error_kind if same and same[0].last_error_kind else "auth"
        return [
            {
                "message": conn.status_detail or "the key was rejected by the source",
                "kind": kind,
                "hint": HINTS.get(kind, HINTS["auth"]),
                "detail": next((s.last_error_detail for s in same), ""),
                "labels": [i["label"] for i in states],
                "all": True,
                "since": max(successes) if successes else None,
                "last_attempt": max((s.last_attempt_at for s in same if s.last_attempt_at), default=None),
                "attempts": max((s.failures for s in same), default=0),
                "next": None,
            }
        ]
    off = set(getattr(conn, "switched_off", None) or [])
    states = [i for i in states if i["state"].data_type not in off]  # switched off: not a problem (ADR-0030)
    paused = conn is not None and conn.status != SourceConnection.Status.ACTIVE
    groups: dict = {}
    for item in states:
        s = item["state"]
        if not s.last_error:
            continue
        key = (s.last_error, s.last_error_kind or "invalid", s.last_error_detail)
        groups.setdefault(key, []).append(item)
    problems = []
    for (message, kind, detail), items in groups.items():
        successes = [i["state"].last_success_at for i in items if i["state"].last_success_at]
        attempts = [i["state"].last_attempt_at for i in items if i["state"].last_attempt_at]
        problems.append(
            {
                "message": message,
                "kind": kind,
                "hint": HINTS.get(kind, HINTS["invalid"]),
                "detail": detail,
                "labels": [i["label"] for i in items],
                "all": len(items) == len(states) and len(states) > 1,
                "since": min(successes) if successes else None,
                "last_attempt": max(attempts) if attempts else None,
                "attempts": max(i["state"].failures for i in items),
                "next": None if paused else min(i["state"].next_run_at for i in items),
            }
        )
    return sorted(problems, key=lambda p: -len(p["labels"]))
