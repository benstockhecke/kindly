"""
Groups of people (ADR-0145): one place that changes members, so that the copy under the pseudonym
(core.GroupMembership, read by the worker) never differs from the accounts database. Administration accounts are
never members (they have roles); the database refuses them too (trigger accounts_group_no_admins).
"""

from __future__ import annotations

from django.db import transaction

from .models import ADMIN, PersonGroup, User


class NotAMember(ValueError):
    pass


def _copy(user, group_id: int, present: bool) -> None:
    from core.models import GroupMembership
    from core.rls import ensure_subject, subject_context

    ensure_subject(user.subject_id)
    with subject_context(user.subject_id):
        if present:
            GroupMembership.objects.get_or_create(subject_id=user.subject_id, group_id=group_id)
        else:
            GroupMembership.objects.filter(subject_id=user.subject_id, group_id=group_id).delete()
    from core import medical

    medical.invalidate()  # this process at once; others within seconds


def add(group: PersonGroup, user: User) -> None:
    if user.account_type == ADMIN:
        raise NotAMember("administration accounts have roles, not groups")
    with transaction.atomic():
        group.members.add(user)
        _copy(user, group.pk, True)


def remove(group: PersonGroup, user: User) -> None:
    with transaction.atomic():
        group.members.remove(user)
        _copy(user, group.pk, False)


def delete(group: PersonGroup) -> None:
    """The group and every copy of it; parts and building blocks given to it lose it (core.medical, ADR-0146)."""
    from core.models import BlockAudience, MedicalPart

    for user in list(group.members.all()):
        _copy(user, group.pk, False)
    for part in MedicalPart.objects.all():
        if group.pk in (part.groups or []):
            part.groups = [g for g in part.groups if g != group.pk]
            part.save(update_fields=["groups", "changed_at"])
    for given in BlockAudience.objects.all():
        if group.pk in (given.groups or []):
            given.groups = [g for g in given.groups if g != group.pk]
            given.save(update_fields=["groups", "changed_at"])
    group.delete()
    from core import medical

    medical.invalidate()
