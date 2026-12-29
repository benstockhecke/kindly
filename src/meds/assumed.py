"""Taken unless the person says otherwise (request, 2026-12-15, ADR-0049 addendum): every few minutes the housekeeping
enters the passed intakes of such medications as taken, marked assumed, in each person's own time zone."""

import logging

logger = logging.getLogger("kindly.meds")


def enter_passed(now) -> int:
    from django.contrib.auth import get_user_model
    from django.utils import timezone

    from core.profile import zone
    from core.rls import subject_context

    from . import service
    from .models import Medication

    entered = 0
    people = (
        get_user_model()
        .objects.filter(is_active=True, account_type="person", deletion_requested_at__isnull=True)
        .exclude(subject_id=None)
    )
    for subject_id in people.values_list("subject_id", flat=True):
        with subject_context(subject_id):
            if not Medication.objects.filter(subject_id=subject_id, assume_taken=True).exists():
                continue
            try:
                with timezone.override(zone(subject_id)):
                    entered += service.assume_all(subject_id, now)
            except Exception:  # noqa: BLE001 - one person's data never stops the others
                logger.exception("assumed intake failed")
    return entered
