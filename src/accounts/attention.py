"""
What needs the attention of the administration (ADR-0152, E3): one source for the overview and the counts in the
menu, in two levels.

* **now** ("Jetzt handeln"): a data breach not reported, no backup, the worker without a sign of life, the
  maintenance mode on, a request under the GDPR overdue, the certificate running out, a deadline within a week.
* **soon** ("Bald"): deadlines in their warning time, a request under the GDPR due within a week, professional
  accounts waiting, changes of building blocks waiting for approval, new reports, paused data sources.

Each item names the entry of the menu it belongs to (accounts.admin_nav); an account sees only the items whose
entry it may open. Apps above accounts add theirs through ``core.contributions.admin_attention``. Nothing here is
about a person.
"""

from __future__ import annotations

from dataclasses import dataclass

NOW, SOON = "now", "soon"


@dataclass(frozen=True)
class Item:
    level: str  # NOW or SOON
    text: str
    url: str
    entry: str  # key of the entry in accounts.admin_nav
    count: int = 1  # how many open points it stands for, for the number in the menu


def _own(user) -> list[Item]:
    """What accounts itself knows besides the state of the system."""
    from django.urls import reverse
    from django.utils.translation import gettext as _
    from django.utils.translation import ngettext

    from sources import pause

    from . import system
    from .models import User

    found = list(system.warnings(user))
    if not system.worker_status()["ok"]:
        found.append(
            Item(
                NOW,
                _("The import worker shows no sign of life."),
                reverse("administration:system") + "#worker",
                "system",
            )
        )
    waiting = User.objects.filter(account_type="professional", review="pending").count()
    if waiting:
        found.append(
            Item(
                SOON,
                ngettext(
                    "%(n)d professional account is waiting for review.",
                    "%(n)d professional accounts are waiting for review.",
                    waiting,
                )
                % {"n": waiting},
                reverse("administration:professionals"),
                "professionals",
                waiting,
            )
        )
    paused = len(pause.paused())
    if paused:
        found.append(
            Item(
                SOON,
                ngettext(
                    "%(n)d data source is paused for everybody.", "%(n)d data sources are paused for everybody.", paused
                )
                % {"n": paused},
                reverse("administration:sources"),
                "sources",
                paused,
            )
        )
    if user.has_perm("feedback.view_feedback"):
        from feedback.models import Feedback

        new = Feedback.objects.filter(status=Feedback.NEW).count()
        if new:
            found.append(
                Item(
                    SOON,
                    ngettext("%(n)d new report from the beta.", "%(n)d new reports from the beta.", new) % {"n": new},
                    reverse("administration:feedback"),
                    "feedback",
                    new,
                )
            )
    return found


def collect(request) -> list[Item]:
    """Everything this account may see, "now" before "soon"; worked out once per request."""
    cached = getattr(request, "_kindly_attention", None)
    if cached is not None:
        return cached
    from core.contributions import admin_attention

    from .admin_nav import ENTRIES

    user = request.user
    items = _own(user)
    for provider in admin_attention:
        items.extend(provider(user))
    items = [i for i in items if i.entry in ENTRIES and ENTRIES[i.entry].allowed(user)]
    items.sort(key=lambda i: i.level != NOW)
    request._kindly_attention = items
    return items


def counts(request) -> dict[str, int]:
    """entry key -> the number of its open points, for the menu."""
    found: dict[str, int] = {}
    for item in collect(request):
        found[item.entry] = found.get(item.entry, 0) + item.count
    return found
