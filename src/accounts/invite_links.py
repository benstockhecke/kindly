"""
Invitation links (ADR-0073): during the beta nobody signs up without an
invitation. Besides the personal invitation by email (accounts.invitations)
the administration can create links that anyone holding them may use, for a
number of people and a limited time.

Opening a link (``accept``) only notes it in the session and leads to the
sign-up form (personal or professional, as the link says). Sign-up is open
while a usable link is noted (``AccountAdapter.is_open_for_signup``); the
use is counted when the account is created (``claim``, under a row lock, so
a link for one person cannot be used twice at the same moment).
"""

from __future__ import annotations

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse

from .models import InviteLink

SESSION_KEY = "kindly_invite_link"


def pending(request) -> InviteLink | None:
    """The usable invitation link noted in this session, if any."""
    token = request.session.get(SESSION_KEY) if hasattr(request, "session") else None
    if not token:
        return None
    link = InviteLink.objects.filter(token=token).first()
    return link if link and link.usable() else None


def url(request, link: InviteLink) -> str:
    return request.build_absolute_uri(reverse("invite_link", args=[link.token]))


def accept(request, token: str):
    link = InviteLink.objects.filter(token=token).first()
    if request.user.is_authenticated:
        return _own_area(request, link)
    if link is None or not link.usable():
        return render(
            request, "account/invite_link_invalid.html", {"state": link.state() if link else "unknown"}, status=410
        )
    request.session[SESSION_KEY] = link.token
    topic = request.GET.get("topic", "")
    if topic:  # an invitation straight into one topic (Zielgruppen Z0.1): chosen in the guided start
        from core.modules import START_TOPIC, offered_packages

        if topic in offered_packages() and topic != "start":
            request.session[START_TOPIC] = topic
    return redirect("signup_professional" if link.account_type == InviteLink.PROFESSIONAL else "account_signup")


def _own_area(request, link):
    """A caring relative, signed in, follows an invitation for persons: their own area becomes a second role behind
    the same sign-in (ADR-0154). Everybody else who is signed in just goes to the start page."""
    from . import profiles

    login = profiles.login_of(request.user)
    if (
        link is None
        or not link.usable()
        or link.account_type == InviteLink.PROFESSIONAL
        or not login.is_relative
        or login.login_id is not None
        or login.profiles.filter(account_type="person").exists()
    ):
        return redirect("home")
    request.session[SESSION_KEY] = link.token
    link = claim(request)
    profile = profiles.create(login, "person", request)
    record(link, profile)
    profiles.switch(request, profile)
    return redirect("home")


def claim(request) -> InviteLink:
    """Count the use of the noted link for a new account (called just before
    the account is saved; ``record`` notes it afterwards). Raises
    PermissionDenied if the link was used up or revoked in the meantime."""
    token = request.session.get(SESSION_KEY)
    with transaction.atomic():
        link = InviteLink.objects.select_for_update().filter(token=token).first()
        if link is None or not link.usable():
            raise PermissionDenied("invitation link no longer usable")
        link.uses += 1
        link.save(update_fields=["uses"])
    request.session.pop(SESSION_KEY, None)
    return link


def record(link: InviteLink, user) -> None:
    from .models import InviteLinkUse

    InviteLinkUse.objects.create(link=link, user=user)
