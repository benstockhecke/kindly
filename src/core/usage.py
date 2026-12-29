"""
Counting use without measuring people (Zielgruppen Z0.2, ADR-0122).

What is kept: per week and function the number of accounts that used it, and once a week how many accounts
have a data source, a share or a note for the report, and which topics. Only sums: no account, no pseudonym,
no content, no third party, nothing in the browser.

* Functions: the first request to a function in a week marks it in the person's session and adds one to
  the sum. Several devices of one person count more than once; that is the price of keeping nothing per
  person (ADR-0122).
* The weekly figures: housekeeping queues one job per pseudonym and week (``queue_week``); the worker looks,
  in that person's context only, whether there is a source, a share or a report note and which topics are on,
  and adds one to each sum (``count_subject``).
"""

from __future__ import annotations

from datetime import date, timedelta

from django.db import connections
from django.utils import timezone

from .contributions import Contributions
from .routers import DATABASE

SESSION_KEY = "kindly_usage"
KIND = "core.usage"
# Pages of the core that count as a function of their own (modules count by their key).
CORE_FEATURES = frozenset(
    {
        "sources",
        "sharing",
        "visit",
        "health",
        "analysis",
        "goals",
        "reminders",
        "contacts",
        "documents",
        "planner",
        "assistant",
        "nutrition",
    }
)


# What a person has, asked by the apps that know it (ADR-0098: core imports no app above it): key -> (metric,
# function (subject_id) -> True/False), called in the person's context. Metrics: "source", "sharing".
facts = Contributions("weekly facts of use: does the person have …")
# Which data sources the person has connected, and whether each needs their attention (ADR-0151): the sources page
# of the administration shows the sums per source. function (subject_id) -> [(source key, needs attention)].
from .contributions import Provider  # noqa: E402

connected_sources = Provider("the person's connected sources", default=lambda subject_id: [])


def week_of(day: date | None = None) -> date:
    day = day or timezone.localdate()
    return day - timedelta(days=day.weekday())


def bump(metric: str, key: str = "", week: date | None = None, by: int = 1) -> None:
    """Add to one sum; atomic, also with many workers at once."""
    with connections[DATABASE].cursor() as cursor:
        cursor.execute(
            "INSERT INTO usage_count (week, metric, key, count) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (week, metric, key) DO UPDATE SET count = usage_count.count + EXCLUDED.count",
            [week or week_of(), metric, key[:60], by],
        )


def feature_of(namespace: str, url_name: str) -> str:
    from .modules import owners

    found = owners(namespace, url_name)
    if found:
        return found[0]
    return namespace if namespace in CORE_FEATURES else ""


def mark(request, feature: str) -> None:
    """The first use of a function this week in this session adds one to its sum."""
    if not feature or not hasattr(request, "session"):
        return
    week = week_of().isoformat()
    seen = request.session.get(SESSION_KEY) or {}
    if seen.get("week") != week:
        seen = {"week": week, "used": []}
    if feature in seen["used"]:
        return
    try:
        bump("feature", feature)
    except Exception:  # noqa: BLE001 - counting must never stop a page
        return
    seen["used"] = [*seen["used"], feature]
    request.session[SESSION_KEY] = seen


def queue_week() -> int:
    """One job per pseudonym and week (owner role, like health.service.queue_remap); a week is queued once."""
    from .models import Job, Subject

    week = week_of()
    subjects = list(Subject.objects.values_list("pk", flat=True))
    now = timezone.now()
    added = Job.objects.bulk_create(
        [Job(kind=KIND, ref=f"usage:{week.isoformat()}:{s}", subject_id=s, priority=1, due_at=now) for s in subjects],
        ignore_conflicts=True,
    )
    return len(added)


def count_subject(ref: str, subject_id) -> bool:
    """In the person's context: what they have, added to the week's sums. Nothing about them is kept."""
    from .rls import subject_context

    week = date.fromisoformat(ref.split(":")[1])
    with subject_context(subject_id):
        from .models import ProfileSettings

        packages = ProfileSettings.objects.filter(subject_id=subject_id).values_list("packages", flat=True).first()
        if packages is None:  # a professional or an account that never chose: not one of the persons
            return True
        has = {}
        for _key, (metric, ask) in facts.items():
            has[metric] = has.get(metric, False) or bool(ask(subject_id))
        sources = list(connected_sources(subject_id))
    bump("persons", "", week)
    for source, attention in sources:
        bump("connection", source, week)
        if attention:
            bump("source_attention", source, week)
    for metric in ("source", "sharing"):
        if has.get(metric):
            bump(metric, "", week)
    for key in packages or []:
        bump("topic", str(key), week)
    return True


def summary(weeks: int = 8) -> dict:
    """For the administration: the last weeks' sums (the accounts still active come from accounts.administration)."""
    from .models import UsageCount

    since = week_of() - timedelta(weeks=weeks - 1)
    rows = list(UsageCount.objects.filter(week__gte=since).order_by("week"))
    columns = sorted({r.week for r in rows})
    per = {}
    for r in rows:
        per.setdefault((r.metric, r.key), {})[r.week] = r.count
    persons = per.get(("persons", ""), {})

    def share(metric):
        return [{"week": w, "count": per.get((metric, ""), {}).get(w, 0), "of": persons.get(w, 0)} for w in columns]

    latest = columns[-1] if columns else None

    def per_source(metric):
        return {k: per[(m, k)].get(latest, 0) for m, k in per if m == metric} if latest else {}

    features = sorted({k for m, k in per if m == "feature"})
    topics = sorted({k for m, k in per if m == "topic"})
    return {
        "weeks": columns,
        "source": share("source"),
        "sharing": share("sharing"),
        "persons": [persons.get(w, 0) for w in columns],
        "connections": per_source("connection"),
        "connections_attention": per_source("source_attention"),
        "connections_week": latest,
        "features": [{"key": k, "counts": [per[("feature", k)].get(w, 0) for w in columns]} for k in features],
        "topics": [{"key": k, "counts": [per[("topic", k)].get(w, 0) for w in columns]} for k in topics],
    }
