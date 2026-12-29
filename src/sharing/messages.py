"""
Messages between a person and a professional they share with (ADR-0149).

* Only along a share **to a professional account**, and only while it is active; the person can close the
  conversation per share (``Share.messages_off``), what was written stays.
* Encrypted with the person's key (core.notes), as the notes for the next session (ADR-0051).
* Not an emergency channel: the pages say so, and where to get help at once.
* Notifications by email follow the recipient's settings (``User.message_mail``); a mail never says who wrote or
  what, only that there is something new.
"""

from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from core import notes as crypto

from .domains import MESSAGE_ROLES
from .models import ACCOUNT, Message, Share

MAX = 4000
PER_HOUR = 30  # messages per share and side


class Refused(Exception):
    pass


def ref(message) -> str:
    return f"message-{message.uid}"


def text(message) -> str:
    try:
        return crypto.decrypt(message.box, subject_id=message.subject_id, ref=ref(message))["text"]
    except Exception:  # noqa: BLE001 - a key that is gone: marked, not an empty text
        return "–"


def possible(share, now=None) -> bool:
    """A share along which messages can be written now."""
    now = now or timezone.now()
    return (
        share.kind == ACCOUNT and share.role in MESSAGE_ROLES and share.grantee_id is not None and share.is_active(now)
    )


def send(share, sender: str, body: str) -> Message:
    body = (body or "").strip()
    if not body:
        raise Refused("empty")
    if not possible(share):
        raise Refused("closed")
    if share.messages_off:
        raise Refused("off")
    recent = Message.objects.filter(
        share_id=share.pk, sender=sender, created_at__gt=timezone.now() - timedelta(hours=1)
    ).count()
    if recent >= PER_HOUR:
        raise Refused("too_many")
    message = Message(subject_id=share.subject_id, share=share, sender=sender, box={})
    message.box = crypto.encrypt({"text": body[:MAX]}, subject_id=share.subject_id, ref=ref(message))
    message.save()
    notify(share, sender)
    return message


def thread(share, limit: int = 200) -> list[dict]:
    found = Message.objects.filter(share_id=share.pk).order_by("-created_at")[:limit]
    return [{"message": m, "text": text(m), "at": m.created_at, "mine_side": m.sender} for m in reversed(list(found))]


def mark_read(share, reader_side: str) -> int:
    """The other side's messages in this conversation are read now."""
    other = Message.PERSON if reader_side == Message.GRANTEE else Message.GRANTEE
    return Message.objects.filter(share_id=share.pk, sender=other, read_at__isnull=True).update(read_at=timezone.now())


def unread_for_person(subject_id) -> int:
    return Message.objects.filter(subject_id=subject_id, sender=Message.GRANTEE, read_at__isnull=True).count()


def has_conversations(subject_id) -> bool:
    """Whether the head shows the icon of the messages (ADR-0167, E4): a share along which messages can be written,
    or a message at all. One query."""
    from django.db.models import Q

    return Share.objects.filter(
        Q(kind=ACCOUNT, role__in=MESSAGE_ROLES, grantee__isnull=False, revoked_at__isnull=True)
        | Q(pk__in=Message.objects.filter(subject_id=subject_id).values("share_id")),
        subject_id=subject_id,
    ).exists()


def unread_for_professional(subject_id) -> int:
    # Row-Level Security shows only conversations of active shares to this professional
    return Message.objects.filter(share__grantee_id=subject_id, sender=Message.PERSON, read_at__isnull=True).count()


def conversations(shares, side: str) -> list[dict]:
    """Per share: the last message and how many of the other side's are unread."""
    other = Message.PERSON if side == Message.GRANTEE else Message.GRANTEE
    from django.db.models import Count, Max, Q

    # two queries for all shares, not two per share (AP8, FUI-09)
    ids = [s.pk for s in shares]
    counted = {
        r["share_id"]: r
        for r in Message.objects.filter(share_id__in=ids)
        .values("share_id")
        .annotate(latest=Max("id"), unread=Count("id", filter=Q(sender=other, read_at__isnull=True)))
    }
    lasts = Message.objects.in_bulk([r["latest"] for r in counted.values()])
    found = []
    for share in shares:
        row = counted.get(share.pk) or {}
        last = lasts.get(row.get("latest"))
        found.append(
            {
                "share": share,
                "last": last,
                "last_text": text(last) if last else "",
                "unread": row.get("unread", 0),
                "open": possible(share) and not share.messages_off,
                "active": possible(share),
            }
        )
    return sorted(found, key=lambda c: c["last"].created_at if c["last"] else c["share"].created_at, reverse=True)


def person_shares(subject_id):
    return [
        s
        for s in Share.objects.filter(subject_id=subject_id, kind=ACCOUNT, role__in=MESSAGE_ROLES)
        .exclude(grantee_id=None)
        .order_by("-created_at")
    ]


# --- Mail -----------------------------------------------------------------------------------------------------


def _recipient(share, sender: str):
    from django.contrib.auth import get_user_model

    subject = share.grantee_id if sender == Message.PERSON else share.subject_id
    return (
        get_user_model().objects.filter(subject_id=subject, is_active=True, deletion_requested_at__isnull=True).first()
    )


def notify(share, sender: str) -> None:
    """At once: one mail, then none until the recipient has opened their messages. Daily: noted for the evening."""
    user = _recipient(share, sender)
    if user is None or user.message_mail == "off" or user.message_mail_pending is not None:
        return
    now = timezone.now()
    _users().filter(pk=user.pk).update(message_mail_pending=now)
    if user.message_mail == "now":
        _mail(user)
        _users().filter(pk=user.pk).update(message_mail_last=now)


def _users():
    from django.contrib.auth import get_user_model

    return get_user_model().objects


def opened(user) -> None:
    """The person looked at their messages: the next new one may send a mail again."""
    if user.message_mail_pending is not None:
        _users().filter(pk=user.pk).update(message_mail_pending=None)


def send_daily(now=None) -> int:
    """From housekeeping: in the evening (18:00 Europe/Berlin or later) one mail to whoever chose "once a day" and
    has new messages, at most one a day."""
    from django.contrib.auth import get_user_model

    now = now or timezone.now()
    local = timezone.localtime(now)
    if local.hour < 18:
        return 0
    start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    sent = 0
    waiting = get_user_model().objects.filter(
        message_mail="daily", message_mail_pending__isnull=False, is_active=True, deletion_requested_at__isnull=True
    )
    for user in waiting:
        if user.message_mail_last and user.message_mail_last >= start:
            continue
        _mail(user)
        _users().filter(pk=user.pk).update(message_mail_last=now)
        sent += 1
    return sent


def _mail(user) -> None:
    from django.conf import settings
    from django.core.mail import send_mail
    from django.template.loader import render_to_string
    from django.utils import translation

    from core.address import language_for

    origins = getattr(settings, "CSRF_TRUSTED_ORIGINS", [])
    path = "/care/messages/" if getattr(user, "accompanies", False) else "/sharing/messages/"
    with translation.override(language_for(user)):
        context = {
            "user": user,
            "url": (origins[0] if origins else "") + path,
            "brand": getattr(settings, "KINDLY_BRAND_NAME", "kindly"),
        }
        subject = render_to_string("sharing/email/message_subject.txt", context).strip()
        try:
            send_mail(
                subject,
                render_to_string("sharing/email/message_body.txt", context),
                settings.DEFAULT_FROM_EMAIL,
                [user.mail_to],
            )
        except OSError:
            pass  # in the operations log (core.mail); the message itself is there
