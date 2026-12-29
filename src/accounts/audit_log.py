"""
The audit log (ADR-0148, ``AuditEvent``): what administration accounts did and looked at.

* **Every change** the administration records in Django's change history (``LogEntry``: accounts, roles, building
  blocks, medical functions, groups, announcements, maintenance ...) is copied here by a signal, so no page can
  forget it. The change history is cleaned after ``KINDLY_ADMIN_HISTORY_DAYS``; the audit log stays longer.
* **Looking** at something about a person (an account's page, a report with its page image) is written by the
  page itself (``viewed``).
* **The command line** (``manage.py maintenance``, ``invite_user``) writes with the actor "manage.py".
* **A chain:** each entry stores the digest of the one before; ``verify`` finds a changed or missing entry. The web
  process may only add and read (core/grants_accounts.sql); only housekeeping removes old entries.

Never a password, a code, a token or health data; ``detail`` is kindly's own wording of the change.
"""

from __future__ import annotations

import hashlib
import logging
from contextvars import ContextVar

from django.db import DatabaseError, connections, transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

logger = logging.getLogger("kindly.audit")
LOCK = 0x6B696E64  # "kind": one writer at a time, so the chain has no forks
FLAGS = {1: "added", 2: "changed", 3: "deleted"}
_request: ContextVar = ContextVar("kindly_audit_request", default=None)


class RequestMiddleware:
    """Remembers the request of an administration account, so that an entry written by the change-history signal
    knows the (shortened) address too."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        admin = user is not None and user.is_authenticated and (user.is_staff or user.is_superuser)
        token = _request.set(request if admin else None)
        try:
            return self.get_response(request)
        finally:
            _request.reset(token)


def _digest(previous: str, e) -> str:
    parts = [previous, e.at.isoformat(), str(e.actor_id or ""), e.actor, e.action, e.target, e.detail, e.ip or ""]
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def write(action: str, target: str = "", detail: str = "", *, actor=None, actor_name: str = "", request=None) -> None:
    from .audit import client_ip
    from .models import AuditEvent

    request = request or _request.get()
    if (
        actor is None
        and request is not None
        and getattr(request, "user", None) is not None
        and request.user.is_authenticated
    ):
        actor = request.user
    try:
        with transaction.atomic(using="default"):
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(%s)", [LOCK])
            previous = AuditEvent.objects.order_by("-id").values_list("digest", flat=True).first() or ""
            entry = AuditEvent(
                at=timezone.now(),
                actor_id=getattr(actor, "pk", None),
                actor=(getattr(actor, "email", "") or actor_name)[:254],
                action=action[:60],
                target=target[:120],
                detail=(detail or "")[:300],
                ip=client_ip(request) or None,
                previous=previous,
            )
            entry.digest = _digest(previous, entry)
            entry.save()
    except DatabaseError:
        logger.error("audit log not written: %s %s", action, target)


def viewed(request, target: str, detail: str = "") -> None:
    write("viewed", target, detail, request=request)


from core.administration import viewed as _viewed_provider  # noqa: E402

_viewed_provider.provide(viewed)


def verify() -> dict:
    """Recompute the chain: {"entries": n, "broken": id of the first entry that does not fit, or None}."""
    from .models import AuditEvent

    previous, count = None, 0
    for e in AuditEvent.objects.order_by("id").iterator():
        count += 1
        if previous is not None and e.previous != previous:
            return {"entries": count, "broken": e.pk}
        if _digest(e.previous, e) != e.digest:
            return {"entries": count, "broken": e.pk}
        previous = e.digest
    return {"entries": count, "broken": None}


@receiver(post_save, sender="admin.LogEntry", dispatch_uid="kindly-audit-from-history")
def _from_history(sender, instance, created, **kwargs):
    if not created:
        return
    model = instance.content_type.model if instance.content_type_id else ""
    if instance.object_id:
        target = f"{model}:{instance.object_id}"
    else:
        target = instance.object_repr or model
    write(
        FLAGS.get(instance.action_flag, "changed"),
        target,
        instance.get_change_message() or instance.change_message,
        actor=instance.user,
    )
