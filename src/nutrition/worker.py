"""Names nobody has looked at yet (ADR-0089): the assistant process takes the
people marked as pending, collects the names of their recent diary days and
puts them into the shared directory, in code or, with the person's key,
by the sealed-off model (matching.py). Runs about once a minute."""

from __future__ import annotations

import logging
from datetime import timedelta

from django.utils import timezone

from core.contributions import ai_completion
from core.rls import subject_context

from . import matching
from .models import Pending

logger = logging.getLogger("kindly.nutrition")
DAYS = 60


def diary_names(subject_id) -> list[str]:
    from health.meals import DIARIES
    from sources.models import RawRecord

    since = timezone.now() - timedelta(days=DAYS)
    names = []
    for payload in RawRecord.objects.filter(
        subject_id=subject_id, source__in=DIARIES, data_type="diary", deleted_at__isnull=True, occurred_at__gte=since
    ).values_list("payload", flat=True):
        names += [e.get("name") for e in (payload or {}).get("entries") or [] if isinstance(e, dict)]
    return [n for n in names if isinstance(n, str)]


def resolve_pending(limit: int = 3) -> int:
    done = 0
    # The database lets the assistant role see and delete only these markers across people (migration 0001).
    for subject_id in list(Pending.objects.order_by("created_at").values_list("subject_id", flat=True)[:limit]):
        with subject_context(subject_id):
            try:
                matching.resolve(diary_names(subject_id), ai_completion(subject_id))
            except Exception as error:  # noqa: BLE001 - the marker goes; the page sets it again if needed
                logger.warning("food names failed: %s", type(error).__name__)
            Pending.objects.filter(subject_id=subject_id).delete()
        done += 1
    return done
