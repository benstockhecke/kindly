"""The devices of offline use and the entries taken once (ADR-0163). Within the person's own rows (RLS)."""

from __future__ import annotations

import uuid
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from core.routers import DATABASE

from .models import OfflineDevice, OnceKey

ONCE_DAYS = 30
SILENT_DAYS = 30
REMOVED_DAYS = 90  # a removed device is still told so for this long
LABEL = 80


def person_may(user) -> bool:
    """Only a person's own area (ADR-0163, 6): no professional, no caring relative, no administration."""
    return bool(
        user.is_authenticated
        and getattr(user, "subject_id", None)
        and not getattr(user, "accompanies", False)
        and not user.is_staff
        and not user.is_superuser
    )


def register(subject_id, device: uuid.UUID, label: str) -> OfflineDevice | None:
    """A device sets up offline use; None when it was removed before (it must delete, not come back)."""
    found = OfflineDevice.objects.filter(subject_id=subject_id, device=device).first()
    if found is not None:
        return None if found.removed_at else found
    return OfflineDevice.objects.create(subject_id=subject_id, device=device, label=(label or "").strip()[:LABEL])


def check(subject_id, device: uuid.UUID) -> str:
    """ "ok" (and seen now), "removed" (delete everything) or "unknown" (not set up for this person)."""
    found = OfflineDevice.objects.filter(subject_id=subject_id, device=device).first()
    if found is None:
        return "unknown"
    if found.removed_at:
        return "removed"
    OfflineDevice.objects.filter(pk=found.pk).update(seen_at=timezone.now())
    return "ok"


def listed(subject_id) -> list[OfflineDevice]:
    now = timezone.now()
    OfflineDevice.objects.filter(subject_id=subject_id, removed_at__lt=now - timedelta(days=REMOVED_DAYS)).delete()
    # 30 days without contact: the device cannot open its copy any more and deletes it (frontend: vault.VALID_DAYS)
    OfflineDevice.objects.filter(subject_id=subject_id, seen_at__lt=now - timedelta(days=SILENT_DAYS)).delete()
    return list(OfflineDevice.objects.filter(subject_id=subject_id, removed_at__isnull=True))


def remove(subject_id, device: uuid.UUID) -> bool:
    return bool(
        OfflineDevice.objects.filter(subject_id=subject_id, device=device, removed_at__isnull=True).update(
            removed_at=timezone.now()
        )
    )


def taken(subject_id, key: uuid.UUID) -> bool:
    """Whether this entry was taken before."""
    return OnceKey.objects.filter(subject_id=subject_id, key=key).exists()


def take(subject_id, key: uuid.UUID) -> None:
    """Note that this entry was taken; old notes of the person go at the same time."""
    OnceKey.objects.filter(subject_id=subject_id, created_at__lt=timezone.now() - timedelta(days=ONCE_DAYS)).delete()
    try:
        with transaction.atomic(using=DATABASE):
            OnceKey.objects.create(subject_id=subject_id, key=key)
    except IntegrityError:
        pass  # sent twice at the same moment: taken already
