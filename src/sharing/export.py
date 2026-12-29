"""This app's sections of the personal data export (ADR-0098, accounts.data).
What I share and what is shared with me, without the other person's
identity (it belongs to them)."""

from __future__ import annotations

from core.contributions import export


def notes(user) -> list:
    """My notes for the people I share with, readable (test of 2026-12-07, DB-01)."""
    from core import notes as crypto

    from .models import ShareNote

    return [
        {
            "share": n.share.label,
            **crypto.for_export(n.box, subject_id=n.subject_id, ref=f"sharenote-{n.pk}"),
            "created_at": n.created_at,
        }
        for n in ShareNote.objects.filter(subject_id=user.subject_id).select_related("share").order_by("created_at")
    ]


def accesses(user) -> list:
    """When the other side looked at what I share (Art. 15 (1) c GDPR; DB-02)."""
    from .models import ShareAccess

    return [
        {"share__label": a.share.label, "viewed_at": a.viewed_at}
        for a in ShareAccess.objects.filter(share__subject_id=user.subject_id)
        .select_related("share")
        .order_by("viewed_at")
    ]


def conversation(user) -> list:
    """Messages with professionals (ADR-0149): the person's own conversations, in plain text."""
    from core import notes as crypto

    from . import messages as M
    from .models import Message

    found = Message.objects.filter(subject_id=user.subject_id).select_related("share").order_by("created_at")
    return [
        {
            "share": m.share.label,
            "from": "me" if m.sender == Message.PERSON else "professional",
            **crypto.for_export(m.box, subject_id=m.subject_id, ref=M.ref(m)),
            "written_at": m.created_at,
            "read_at": m.read_at,
        }
        for m in found
    ]


def register() -> None:
    from .models import Share, ShareRequest

    export.add("share_notes", notes, order=380)
    export.add("share_views", accesses, order=390)
    export.add("messages", conversation, order=395)

    from core.sealed import readable

    export.add(
        "shares",
        lambda user: readable(
            Share.objects.filter(subject_id=user.subject_id).order_by("created_at"),
            "label",
            "role",
            "domains",
            "items",
            "focus",
            "valid_until",
            "consent_version",
            "created_at",
            "revoked_at",
            sealed=("label",),
        ),
        order=190,
    )
    export.add(
        "shared_with_me",
        lambda user: list(
            Share.objects.filter(grantee_id=user.subject_id)
            .order_by("created_at")
            .values("role", "domains", "items", "focus", "valid_until", "created_at", "revoked_at")
        ),
        order=200,
    )
    # ADR-0036: my open requests for a focus (written by me)
    export.add(
        "focus_requests",
        lambda user: list(ShareRequest.objects.filter(share__grantee_id=user.subject_id).values("focus", "created_at")),
        order=210,
    )
