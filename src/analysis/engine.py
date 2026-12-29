"""
The engine (ADR-0017): the worker does the orders.

The worker may see across subjects only *that* an order is waiting or
running (policy ``worker_pending``); it does each order in the subject's
context: rebuild the features from the common model, load the daily matrix,
run the recipe, store the result.

A failure is stored as the kind of error only (no values, no free text).
"""

from __future__ import annotations

import logging
import math
from datetime import timedelta

from django.utils import timezone

from core.rls import session_subject

from . import data, schedule
from .models import AnalysisRun
from .recipes import RECIPES

logger = logging.getLogger("kindly.analysis")

LEASE = timedelta(minutes=30)  # a run "running" longer than this was interrupted


def pending_runs(limit: int = 5) -> list[tuple[int, object]]:
    now = timezone.now()
    waiting = AnalysisRun.objects.filter(status=AnalysisRun.Status.QUEUED)
    stuck = AnalysisRun.objects.filter(status=AnalysisRun.Status.RUNNING, started_at__lt=now - LEASE)
    return list((waiting | stuck).order_by("created_at").values_list("pk", "subject_id")[:limit])


def process_runs() -> int:
    done = 0
    for run_id, subject_id in pending_runs():
        done += process_run(run_id, subject_id)
    return done


def _clean(value):
    """JSON without NaN/inf (they are not valid JSON)."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if hasattr(value, "item"):  # numpy scalars
        return _clean(value.item())
    return value


def process_run(run_id: int, subject_id) -> bool:
    """Do one order. Returns False if another worker has it."""
    with session_subject(subject_id):
        now = timezone.now()
        claimable = AnalysisRun.objects.filter(pk=run_id).filter(
            status=AnalysisRun.Status.QUEUED
        ) | AnalysisRun.objects.filter(pk=run_id, status=AnalysisRun.Status.RUNNING, started_at__lt=now - LEASE)
        if not claimable.update(status=AnalysisRun.Status.RUNNING, started_at=now):
            return False
        run = AnalysisRun.objects.get(pk=run_id)
        recipe = RECIPES.get(run.recipe)
        fields = ["status", "finished_at", "recipe_version", "result", "error", "data_from", "data_to"]
        try:
            if recipe is None:
                raise LookupError("unknown recipe")
            data.rebuild(subject_id)
            features = data.feature_catalogue()
            frame, result = recipe.run(data, run.params, features)
            if len(frame.index):
                run.data_from, run.data_to = frame.index.min().date(), frame.index.max().date()
            run.result, run.recipe_version = _clean(result), recipe.version
            run.status, run.error = AnalysisRun.Status.DONE, ""
        except Exception as exc:  # noqa: BLE001 - an order must never stop the worker
            logger.warning("analysis run failed: %s", type(exc).__name__)
            run.status, run.error = AnalysisRun.Status.FAILED, type(exc).__name__[:300]
        run.finished_at = timezone.now()
        AnalysisRun.objects.filter(pk=run.pk).update(**{f: getattr(run, f) for f in fields})
        schedule.forget_older(run)
    return True
