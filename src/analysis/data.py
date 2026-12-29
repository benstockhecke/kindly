"""
The analysis data basis (ADR-0017): the only place where the engine reads
data. A later move of the data to DuckDB (time series) changes this module
only.

Runs inside the subject's context (RLS); nothing here names a subject except
for writing rows.
"""

from __future__ import annotations

from datetime import date

from django.db import connections, transaction
from django.utils import timezone

from core.routers import DATABASE

from .features import DERIVED, SLEEP, catalogue, compute, sleep_periods
from .models import FeatureValue


def _concepts():
    from health.models import catalogue

    return catalogue()


def data_mark(subject_id) -> str:
    """What the stored features were computed from (DA-11): the state of the
    values and episodes (how many, the newest id: every new translation
    writes new rows), the source order, the feature versions and the day
    (some features depend on today). Equal marks: nothing to recompute."""
    import hashlib
    import json

    from django.db.models import Count, Max

    from health.models import Episode, Observation
    from health.priority import stored

    state = [
        Observation.objects.filter(subject_id=subject_id).aggregate(n=Count("id"), last=Max("id")),
        Episode.objects.filter(subject_id=subject_id).aggregate(n=Count("id"), last=Max("id")),
        stored(),
        sorted((code, f.version) for code, f in feature_catalogue().items()),
        timezone.localdate().isoformat(),
    ]
    return hashlib.sha256(json.dumps(state, sort_keys=True, default=str).encode()).hexdigest()


def rebuild(subject_id) -> dict | None:
    """Compute every feature from the common model and store what changed.
    Returns {feature code: number of days}, or None when the data did not
    change since the last time (DA-11: before, four full rebuilds a day).

    Only differences are written (ZUG-03 b): new and changed values with
    INSERT … ON CONFLICT, vanished ones deleted. A run without new data
    writes no row."""
    from health.models import Episode, Observation

    from .models import AnalysisSchedule

    mark = data_mark(subject_id)
    if AnalysisSchedule.objects.filter(subject_id=subject_id, features_mark=mark).exists():
        return None
    concepts = _concepts()
    observations = list(Observation.objects.values("concept_id", "day", "value", "source", "provenance", "mapper"))
    episodes = list(Episode.objects.values("kind_id", "day", "start", "end", "tz", "source", "provenance"))
    from health.priority import stored

    values = compute(observations, episodes, concepts, order=stored(), today=timezone.localdate())
    features = catalogue(concepts)
    wanted = {
        (code, day): (value, features[code].version)
        for code, days in values.items()
        if code in features
        for day, value in days.items()
    }
    with transaction.atomic(using=DATABASE):
        # One rebuild per person at a time (two workers, ZUG-03 c): the second
        # waits here and then compares with what the first wrote.
        with connections[DATABASE].cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [f"feature_value:{subject_id}"])
        have = {
            (f, d): (v, ver) for f, d, v, ver in FeatureValue.objects.values_list("feature", "day", "value", "version")
        }
        gone = [key for key in have if key not in wanted]
        changed = [
            FeatureValue(subject_id=subject_id, feature=f, day=d, value=v, version=ver)
            for (f, d), (v, ver) in wanted.items()
            if have.get((f, d)) != (v, ver)
        ]
        by_feature: dict = {}
        for f, d in gone:
            by_feature.setdefault(f, []).append(d)
        for f, days in by_feature.items():
            for i in range(0, len(days), 2000):
                FeatureValue.objects.filter(feature=f, day__in=days[i : i + 2000]).delete()
        FeatureValue.objects.bulk_create(
            changed,
            batch_size=2000,
            update_conflicts=True,
            unique_fields=["subject", "feature", "day"],
            update_fields=["value", "version"],
        )
        AnalysisSchedule.objects.filter(subject_id=subject_id).update(features_mark=mark)
    return {code: len(days) for code, days in values.items()}


def matrix(codes=None, since: date | None = None):
    """A pandas DataFrame: one row per calendar day (gaps as missing values,
    so a shift by one row is a shift by one day), one column per feature."""
    import pandas as pd

    rows = FeatureValue.objects.all()
    if codes is not None:
        rows = rows.filter(feature__in=list(codes))
    if since is not None:
        rows = rows.filter(day__gte=since)
    data = list(rows.values_list("day", "feature", "value"))
    if not data:
        return pd.DataFrame()
    frame = pd.DataFrame(data, columns=["day", "feature", "value"])
    table = frame.pivot(index="day", columns="feature", values="value")
    table.index = pd.to_datetime(table.index)
    return table.reindex(pd.date_range(table.index.min(), table.index.max(), freq="D"))


def device_changes() -> list[date]:
    """Days on which a measuring device changed (ADR-0071): a new device
    measures a little differently, which looks like a change of level.
    ResMed: a further device (its serial number is the account at the
    source) from its first night; Garmin: the ``deviceId`` in a record
    changes. Empty if the records can't be read."""
    from django.db import DatabaseError, transaction
    from django.db.models import Min

    from sources.models import RawRecord

    changes = []
    try:
        with transaction.atomic(using=RawRecord.objects.db):
            firsts = sorted(
                row["first"].date()
                for row in RawRecord.objects.filter(source="resmed", occurred_at__isnull=False, deleted_at__isnull=True)
                .values("external_account_id")
                .annotate(first=Min("occurred_at"))
            )
            changes += firsts[1:]
            last = None
            # the device as a column (DA-29): no payload is read
            for device, at in (
                RawRecord.objects.filter(source="garmin", occurred_at__isnull=False)
                .exclude(device="")
                .order_by("occurred_at")
                .values_list("device", "occurred_at")
                .iterator()
            ):
                if last is not None and device != last:
                    changes.append(at.date())
                last = device
    except DatabaseError:
        return []
    return sorted(set(changes))


def sleep(since: date | None = None) -> tuple[list, list]:
    """Sleep as local wall-clock periods and the days with a recorded night."""
    from health.models import Episode

    rows = Episode.objects.filter(kind_id=SLEEP, start__isnull=False, end__isnull=False)
    if since is not None:
        rows = rows.filter(day__gte=since)
    return sleep_periods(list(rows.values("kind_id", "day", "start", "end", "tz", "provenance")))


def first_day():
    """The first day with a stored feature value, or None."""
    from django.db.models import Min

    return FeatureValue.objects.aggregate(first=Min("day"))["first"]


def stored_features(subject_id=None) -> set[str]:
    """The features with stored values (what the comparison chart can show). With the person named,
    read as a loose index scan, not every row (DA-09)."""
    if subject_id is not None:
        from core.rls import distinct_of

        return set(distinct_of("feature_value", "feature", subject_id))
    return set(FeatureValue.objects.values_list("feature", flat=True).distinct())


def features_with_data(subject_id) -> dict:
    """Features the person has data for (for the order forms): computed from
    the model directly, so the list is right before the first order, too."""
    from health.models import Episode, Observation

    concepts = _concepts()
    features = catalogue(concepts)
    present = {
        f"obs:{c}"
        for c in Observation.objects.filter(subject_id=subject_id).values_list("concept_id", flat=True).distinct()
    }
    kinds = set(Episode.objects.filter(subject_id=subject_id).values_list("kind_id", flat=True).distinct())
    present |= {code for code, (_feature, _func, requires) in DERIVED.items() if set(requires) <= kinds | present}
    return {code: features[code] for code in sorted(present, key=lambda c: str(features[c].name)) if code in features}


_FEATURES: dict = {"concepts": None, "features": None}


def feature_catalogue() -> dict:
    """The features of the catalogue, computed once per version of the concept catalogue (ADR-0115)."""
    concepts = _concepts()
    if _FEATURES["concepts"] is not concepts:
        _FEATURES["features"], _FEATURES["concepts"] = catalogue(concepts), concepts
    return _FEATURES["features"]


def named_periods(subject_id) -> list[dict]:
    """The person's named periods (ADR-0028). Each: key, name, start, end (ISO), own (may be deleted). The periods
    "before" and "with the CPAP therapy" that kindly told from the data are gone (since 2026-12-17); such a period is named by the person."""
    from .models import NamedPeriod

    result = [
        {
            "key": f"p{p.pk}",
            "id": p.pk,
            "name": p.name,
            "start": p.start.isoformat(),
            "end": p.end.isoformat(),
            "own": True,
        }
        for p in NamedPeriod.objects.filter(subject_id=subject_id)
    ]
    return result
