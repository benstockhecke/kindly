"""
Two roles of one person behind one sign-in (ADR-0154).

Many people have one email address and are both: someone who keeps their own
health data and a caring relative of someone else. request, 2026-12-10: "Ein
Wechsel der Rolle soll möglich sein."

The second role is a *profile*: an account of its own (``User`` with its own
pseudonym, its own data, its own kind), but without email address and
password. ``User.login`` points at the account one signs in with. Switching
keeps the session and its sign-in: the middleware hands the pages the profile
as ``request.user``, so Row-Level Security, the kinds of account and every
page work as for any account of that kind. The two roles never see each
other's data; switching is in the security log.

What stays with the sign-in: the pages of allauth (password, second factor,
email address, sessions, re-authentication, signing out) and the security
log. They always see the account one signed in with, whatever role is active.
"""

from __future__ import annotations

import uuid

from django.contrib.auth import get_user_model
from django.db import transaction
from django.urls import Resolver404, resolve

SESSION = "profile"
# Pages of the sign-in itself: always for the account one signed in with.
LOGIN_PATHS = ("/accounts/",)
LOGIN_NAMES = frozenset({"security_log", "session_keep_alive"})
# A profile has no mailbox of its own; this domain is reserved and receives nothing (RFC 2606).
PROFILE_DOMAIN = "profiles.invalid"


def _login_page(request) -> bool:
    path = request.path_info
    if path.startswith(LOGIN_PATHS):
        return True
    try:
        return resolve(path).url_name in LOGIN_NAMES
    except Resolver404:
        return False


def roles(login) -> list:
    """The account one signs in with and its profiles, in this order."""
    if login is None or login.login_id is not None:
        return []
    return [login, *login.profiles.filter(is_active=True, deletion_requested_at__isnull=True).order_by("pk")]


def login_of(user):
    """The account one signs in with, also while a profile is active."""
    return getattr(user, "login_user", None) or user


def create(login, kind: str, request=None):
    """The second role of ``login``: a personal or a relative account behind the same sign-in."""
    from . import audit
    from .models import PERSON, RELATIVE

    if (
        login.login_id is not None
        or login.is_staff
        or login.is_superuser
        or kind not in (PERSON, RELATIVE)
        or login.account_type == kind
    ):
        raise ValueError("no profile of this kind for this account")
    User = get_user_model()
    with transaction.atomic():
        existing = login.profiles.filter(account_type=kind).first()
        if existing is not None:
            return existing
        profile = User.objects.create_user(
            email=f"profile-{uuid.uuid4().hex}@{PROFILE_DOMAIN}",
            password=None,
            account_type=kind,
            login=login,
            language=login.language,
            address=login.address,
        )
    audit.record(request, "profile_created", login, detail=kind)
    return profile


def switch(request, target) -> bool:
    """Make ``target`` the active role of this session (the sign-in itself or one of its profiles)."""
    from . import audit

    login = login_of(request.user)
    if target is None or target not in roles(login):
        return False
    request.session.pop("acting_for", None)  # acting for someone ends with the role it was started in
    if target.pk == login.pk:
        request.session.pop(SESSION, None)
    else:
        request.session[SESSION] = target.pk
    audit.record(request, "profile_switched", login, detail=target.account_type)
    return True


class ProfileMiddleware:
    """Hands the pages the active profile as ``request.user`` (``login_user``: the account one signed in with)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        pk = request.session.get(SESSION) if user is not None and user.is_authenticated else None
        if pk:
            profile = (
                get_user_model()
                .objects.filter(pk=pk, login_id=user.pk, is_active=True, deletion_requested_at__isnull=True)
                .first()
            )
            if profile is None:
                request.session.pop(SESSION, None)
            else:
                profile.login_user = user
                request.login_user = user
                if not _login_page(request):
                    request.user = profile
        return self.get_response(request)
