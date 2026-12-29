"""
The daily analyses (ADR-0026, ADR-0027): every analysis without a choice of
the person, kept up to date by kindly itself.

When they run:

* every night at the hour set in the administration (``Schedule``),
* soon after new data arrived (a sync, an upload, an own entry), at most
  every MIN_GAP, so a source that brings a little data every hour does not
  keep the worker busy,
* and, if neither happened today (worker stopped, new person), on the
  first visit of the day.

The worker finds due persons in ``analysis_schedule`` (only pseudonym and
time, policy ``worker_schedule``) and creates the orders in the person's
context, like every other piece of work (ADR-0017). Internally they are
orders with ``requested_by=auto``.
"""

from __future__ import annotations

import logging
import zoneinfo
from datetime import datetime, time, timedelta

from django.conf import settings
from django.utils import timezone

from core.rls import session_subject

from .models import AnalysisRun, AnalysisSchedule
from .recipes import RECIPES, validate

logger = logging.getLogger("kindly.analysis")

DAILY = ("discover", "trends", "normal_ranges", "sleep_regularity")
OPEN = (AnalysisRun.Status.QUEUED, AnalysisRun.Status.RUNNING)
AFTER_NEW_DATA = timedelta(minutes=15)  # wait for the other data types of the same sync
MIN_GAP = timedelta(hours=3)  # new data brings the analyses up to date at most this often
LEASE = timedelta(minutes=30)


def analysis_hour() -> int:
    from sources.models import Schedule

    hour = Schedule.objects.filter(pk=1).values_list("analysis_hour", flat=True).first()
    return 5 if hour is None else hour


def next_night(now: datetime, hour: int | None = None) -> datetime:
    """The next time the clock (time zone of the application) shows ``hour``:00."""
    zone = zoneinfo.ZoneInfo(settings.TIME_ZONE)
    local = now.astimezone(zone)
    at = datetime.combine(local.date(), time(analysis_hour() if hour is None else hour), tzinfo=zone)
    if at <= local:
        at = datetime.combine(local.date() + timedelta(days=1), at.timetz())
    return at


def follow(sender=None, subject_id=None, by_person: bool = False, **kwargs) -> None:
    """core.signals.data_changed: the analyses follow new data (ADR-0098)."""
    data_changed(subject_id, by_person=by_person)


def data_changed(subject_id, now: datetime | None = None, by_person: bool = False) -> None:
    """New data for this person (in their context): the analyses follow soon.
    ``by_person``: the person changed what counts (deleted data, chose which
    source comes first): they wait for it, so no minimum gap to the last run."""
    if subject_id is None:
        return
    now = now or timezone.now()
    entry = AnalysisSchedule.objects.filter(subject_id=subject_id).first()
    if entry is None:
        AnalysisSchedule.objects.create(subject_id=subject_id, due_at=now + AFTER_NEW_DATA)
        return
    soon = (
        now + AFTER_NEW_DATA
        if by_person
        else max(now + AFTER_NEW_DATA, (entry.last_run_at + MIN_GAP) if entry.last_run_at else now)
    )
    if entry.due_at > soon:
        AnalysisSchedule.objects.filter(pk=entry.pk).update(due_at=soon)


def start(subject_id, key: str):
    """A new daily order for ``key``, unless one is waiting already."""
    recipe = RECIPES[key]
    params, _errors = validate(recipe, {}, {})
    # At most one open daily order per recipe, enforced by the database
    # (analysis_run_auto_open, DA-10): two first page views of the day at
    # the same moment end with one order, the second finds the first.
    run, _created = AnalysisRun.objects.get_or_create(
        subject_id=subject_id,
        recipe=recipe.key,
        requested_by=AnalysisRun.Requester.AUTO,
        status__in=OPEN,
        defaults={"recipe_version": recipe.version, "params": params},
    )
    return run


def daily_runs(subject_id, keys, has_data=None) -> dict:
    """The daily analyses ``keys`` as a page shows them: {key: (the latest
    finished one or None, whether a newer one is on its way)}.

    Reading and starting are apart (DA-10, ZUG-06): one query finds the
    person's daily orders without their results, a second loads the result
    of only the finished ones shown. An order is started only when there is
    none from today (or the method changed); older finished ones are deleted
    by the worker (``forget_older``), never on a page view."""
    from health.models import Observation

    keys = list(keys)
    runs: dict = {}
    for run in (
        AnalysisRun.objects.filter(subject_id=subject_id, recipe__in=keys, requested_by=AnalysisRun.Requester.AUTO)
        .order_by("-created_at")
        .defer("result", "params")
    ):
        runs.setdefault(run.recipe, []).append(run)
    found = {}
    for key in keys:
        mine = runs.get(key, [])
        latest = mine[0] if mine else None
        recipe = RECIPES[key]
        outdated = (
            latest is None
            or timezone.localdate(latest.created_at) < timezone.localdate()
            or (latest.status == AnalysisRun.Status.DONE and latest.recipe_version < recipe.version)
        )  # the method changed
        if outdated:
            if has_data is None:
                has_data = Observation.objects.filter(subject_id=subject_id).exists()
                if has_data and not AnalysisSchedule.objects.filter(subject_id=subject_id).exists():
                    AnalysisSchedule.objects.create(subject_id=subject_id, due_at=next_night(timezone.now()))
            if has_data:
                latest = start(subject_id, key)
        done = next((r for r in mine if r.status == AnalysisRun.Status.DONE), None)
        found[key] = (done, latest is not None and latest.status in OPEN)
    shown = [done.pk for done, _updating in found.values() if done is not None]
    results = dict(AnalysisRun.objects.filter(pk__in=shown).values_list("pk", "result")) if shown else {}
    for done, _updating in found.values():
        if done is not None:
            done.result = results.get(done.pk) or {}
    return found


def daily_run(subject_id, key: str, has_data=None):
    return daily_runs(subject_id, [key], has_data)[key]


def daily(subject_id) -> dict:
    """All daily analyses, up to date: {key: (latest finished, updating)}."""
    return daily_runs(subject_id, DAILY)


def daily_discovery(subject_id):
    return daily_run(subject_id, "discover")


# --- The worker ---------------------------------------------------------------------------------


def due(limit: int = 20) -> list[tuple[int, object]]:
    return list(
        AnalysisSchedule.objects.filter(due_at__lte=timezone.now())
        .order_by("due_at")
        .values_list("pk", "subject_id")[:limit]
    )


def process_due() -> int:
    done = 0
    for entry_id, subject_id in due():
        done += refresh(entry_id, subject_id)
    return done


def refresh(entry_id: int, subject_id) -> bool:
    """Start all daily analyses of one person, then wait for the next night."""
    from health.models import Observation

    with session_subject(subject_id):
        now = timezone.now()
        if not AnalysisSchedule.objects.filter(pk=entry_id, due_at__lte=now).update(due_at=now + LEASE):
            return False  # another worker has it
        if Observation.objects.filter(subject_id=subject_id).exists():
            for key in DAILY:
                start(subject_id, key)
        # daily analyses that are no longer daily (HRV alone, before ADR-0028): here, not on a page view
        AnalysisRun.objects.filter(subject_id=subject_id, requested_by=AnalysisRun.Requester.AUTO).exclude(
            recipe__in=DAILY
        ).exclude(status__in=OPEN).delete()
        AnalysisSchedule.objects.filter(pk=entry_id).update(due_at=next_night(now), last_run_at=now)
    return True


def forget_older(run: AnalysisRun) -> None:
    """After a daily analysis is done, the older finished ones of the same
    kind are no longer shown: delete them (in the person's context)."""
    if run.requested_by != AnalysisRun.Requester.AUTO or run.status != AnalysisRun.Status.DONE:
        return
    AnalysisRun.objects.filter(
        subject_id=run.subject_id,
        recipe=run.recipe,
        requested_by=AnalysisRun.Requester.AUTO,
        created_at__lt=run.created_at,
    ).exclude(status__in=OPEN).delete()


def normal_latest(subject_id) -> dict:
    """{concept code: latest 7-day average with its range} from the daily
    normal ranges (keeps them up to date, once a day); only this one result is read."""
    run, _updating = daily_run(subject_id, "normal_ranges")
    result = (run.result or {}) if run else {}
    from health.assess import rated

    return {
        v["code"].removeprefix("obs:"): v["latest"] for v in result.get("values", []) if rated(v["code"], subject_id)
    }
