"""Which announcements a visitor sees now (ADR-0146)."""

from __future__ import annotations

from django.db.models import Q
from django.utils import timezone

from .models import Announcement, Dismissal

SESSION_KEY = "kindly_closed_announcements"  # before signing in: closed ones in the session


def running():
    now = timezone.now()
    return Announcement.objects.filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now), starts_at__lte=now)


def for_request(request) -> list:
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        closed = set(request.session.get(SESSION_KEY, [])) if hasattr(request, "session") else set()
        return [a for a in running().filter(public=True, audience=Announcement.ALL) if a.pk not in closed]
    if user.is_staff or user.is_superuser:
        return []  # the administration sees them on its own page
    kind = Announcement.PROFESSIONALS if getattr(user, "is_professional", False) else Announcement.PERSONS
    wanted = Q(audience=Announcement.ALL) | Q(audience=kind) | Q(audience=Announcement.GROUPS, groups__members=user)
    closed = Dismissal.objects.filter(user=user).values("announcement_id")
    return list(running().filter(wanted).exclude(pk__in=closed).distinct())


def close(request, announcement: Announcement) -> None:
    if not announcement.dismissible:
        return
    user = request.user
    if user.is_authenticated:
        Dismissal.objects.get_or_create(announcement=announcement, user=user)
    else:
        closed = request.session.get(SESSION_KEY, [])
        if announcement.pk not in closed:
            request.session[SESSION_KEY] = [*closed, announcement.pk][-50:]
