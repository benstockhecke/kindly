"""
Running the mappers (ADR-0015).

* ``after_import`` — worker, right after a run or upload: translate what is
  new or changed for that connection. Links are computed when shown
  (ADR-0016), nothing to do here.
* ``queue_remap`` — owner role (migrate on every deploy, housekeeping
  daily): one job ``health.remap`` per pseudonym for the worker (DA-04,
  ADR-0113). Starting the web process never waits for a recomputation; until
  the worker is through, each record shows its earlier, consistent
  translation. ``everything=True`` marks all records for translation first.
* ``remap_one`` — worker, the job: everything pending for one pseudonym, in
  transactions of one page of records (``mapping.BATCH``).
* ``remap_subjects`` — the same at once, for tests and by hand
  (``manage.py remap --now``).

A mapper that fails on one record never breaks the import: the raw data is
stored already; the failure is counted as a warning and the record is tried
again when its mapper changes.
"""

from __future__ import annotations

import logging

from core.rls import subject_context

from .mapping import map_pending

logger = logging.getLogger("kindly.mapping")


def after_import(conn, account: str | None = None) -> tuple[int, int]:
    from sources.models import RawRecord

    try:
        done, warnings = map_pending(
            RawRecord.objects.filter(
                source=conn.source,
                external_account_id=account or conn.external_account_id,
            )
        )
    except Exception as exc:  # noqa: BLE001 - never break an import over the model
        logger.warning("mapping after import failed: %s", type(exc).__name__)
        return 0, 1
    return done, len(warnings)


REMAP_PRIORITY = 20  # after the daily analyses, before regular fetching (core.jobs)


def queue_remap(everything: bool = False) -> int:
    """A job per pseudonym (owner role: lists the pseudonyms, policy owner_list)."""
    from django.utils import timezone

    from core.models import Job, Subject
    from sources.models import RawRecord

    subjects = list(Subject.objects.values_list("pk", flat=True))
    if everything:
        for subject_id in subjects:
            with subject_context(subject_id):
                RawRecord.objects.update(mapped_version="", mapped_sha256="")
    now = timezone.now()
    added = Job.objects.bulk_create(
        [Job(kind="health.remap", ref=str(s), subject_id=s, priority=REMAP_PRIORITY, due_at=now) for s in subjects],
        ignore_conflicts=True,
    )
    logger.info("remap queued subjects=%s", len(subjects))
    return len(added)


def remap_one(subject_id) -> bool:
    from core.rls import session_subject
    from sources.models import RawRecord

    with session_subject(subject_id):
        done, warnings = map_pending(RawRecord.objects.all())
    if done:
        logger.info("remap records=%s warnings=%s", done, len(warnings))
    return bool(done)


def remap_subjects(everything: bool = False) -> dict:
    from core.models import Subject
    from sources.models import RawRecord

    totals = {"subjects": 0, "records": 0, "warnings": 0}
    for subject_id in list(Subject.objects.values_list("pk", flat=True)):
        with subject_context(subject_id):
            if everything:
                RawRecord.objects.update(mapped_version="", mapped_sha256="")
            done, warnings = map_pending(RawRecord.objects.all())
        totals["subjects"] += 1
        totals["records"] += done
        totals["warnings"] += len(warnings)
    logger.info("remap done %s", " ".join(f"{k}={v}" for k, v in totals.items()))
    return totals


def latest_values(source: str, limit: int = 12) -> list[dict]:
    """The newest value of each quantity this source delivered recently."""
    from datetime import timedelta

    from django.utils import timezone

    from .models import Concept, Observation
    from .priority import area_of
    from .units import shown_unit
    from .views import fmt

    since = timezone.localdate() - timedelta(days=14)
    latest: dict = {}
    for code, day, value in (
        Observation.objects.filter(source=source, day__gte=since, episode__isnull=True)
        .order_by("concept_id", "-day")
        .values_list("concept_id", "day", "value")
    ):
        latest.setdefault(code, (day, value))
    concepts = Concept.objects.in_bulk(list(latest))
    items = [
        {
            "code": c,
            "name": concepts[c].name,
            "day": d,
            "value": fmt(v, concepts[c]),
            "unit": shown_unit(concepts[c].unit, c),
            "area": area_of(concepts[c]),
        }
        for c, (d, v) in latest.items()
        if c in concepts and concepts[c].kind == "quantity"
    ]
    return sorted(items, key=lambda i: (-i["day"].toordinal(), i["name"]))[:limit]
