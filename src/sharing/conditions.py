"""
Conditions of modules that depend on shares (Zielgruppen Z10, ADR-0132): recovery only together with addiction
counselling. Registered in core.modules.MODULE_CONDITIONS by this app, which knows the shares.
"""

from __future__ import annotations

COUNSELLING = "addiction"  # the profession of the counselling account (accounts.models.PROFESSIONS)


def with_counselling(user) -> bool:
    """Whether the person shares with an approved professional account of addiction counselling now (in the
    person's context, as every page and every change of modules runs)."""
    from django.contrib.auth import get_user_model
    from django.utils import timezone

    from core.medical import allowed

    from .models import Share

    if user is None or not getattr(user, "subject_id", None) or not allowed("recovery", user.subject_id):
        return False
    now = timezone.now()
    grantees = [
        s.grantee_id
        for s in Share.objects.filter(subject_id=user.subject_id, kind="account", revoked_at__isnull=True)
        if s.is_active(now)
    ]
    if not grantees:
        return False
    return (
        get_user_model()
        .objects.filter(subject_id__in=grantees, account_type="professional", profession=COUNSELLING, review="approved")
        .exists()
    )


def register() -> None:
    from core.modules import MODULE_CONDITIONS

    MODULE_CONDITIONS["recovery"] = with_counselling
