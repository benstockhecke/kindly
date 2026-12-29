"""
Invite a person: create their account and email them a link to set a password.

There is deliberately no separate invitation system (the common package
django-invitations is GPL-licensed). Instead the invitation reuses allauth's
password-reset flow, which is already hardened: the link contains a signed,
single-use token that expires (Django's PASSWORD_RESET_TIMEOUT, 3 days by
default) and becomes invalid once a password is set.
"""

from allauth.account.adapter import get_adapter

# allauth's own generator (also binds the token to the email address); the
# link is checked with this same generator.
from allauth.account.forms import default_token_generator
from allauth.account.models import EmailAddress
from allauth.account.utils import user_pk_to_url_str
from allauth.core.context import request_context
from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import HttpRequest


class InvitationError(Exception):
    pass


def invite_user(
    request: HttpRequest,
    email: str,
    *,
    is_staff: bool = False,
    is_superuser: bool = False,
    account_type: str = "person",
    sharer: str = "",
    relation: str = "",
    inviter=None,
    send: bool = True,
):
    """Create an account without a usable password and send the invitation mail.
    ``sharer``: invited because this person shares data (ADR-0033); the mail
    says so, and a professional relation creates a professional account.
    ``send=False``: no mail; the administration hands the link on itself
    (``invitation_url``, ADR-0073)."""
    User = get_user_model()
    with request_context(request):
        email = get_adapter().clean_email(email.strip().lower())

    with transaction.atomic():
        existing = User.objects.filter(email__iexact=email).first()
        if (
            existing is not None
            and existing.is_relative
            and existing.login_id is None
            and account_type == "person"
            and not (is_staff or is_superuser)
        ):
            # a caring relative gets their own area as a second role behind the same sign-in (ADR-0154)
            from . import profiles

            if existing.profiles.filter(account_type="person").exists():
                raise InvitationError("An account with this email address already exists.")
            profile = profiles.create(existing, "person", request)
            if send:
                role_added(request, existing)
            return profile
        if existing is not None or EmailAddress.objects.filter(email__iexact=email).exists():
            raise InvitationError("An account with this email address already exists.")
        # All rights are given in the same transaction: an administration
        # account must never stay behind without them (production, first admin).
        # The kind is chosen here and never changes (ADR-0142).
        kind = "admin" if is_staff or is_superuser else account_type
        if kind == "admin" and account_type not in ("person", "admin"):
            raise InvitationError("An administration account cannot be a professional account.")
        user = User.objects.create_user(email=email, password=None, account_type=kind, is_superuser=is_superuser)
        if user.is_professional and inviter is not None:
            _check_invitation(request, user, inviter)
        # Unverified until the person proves they can read this mailbox by
        # following the link (see signals.verify_email_on_password_set).
        EmailAddress.objects.create(user=user, email=email, primary=True, verified=False)
        # until the holder chooses: doctors, therapists and practices formally, everybody else informally (ADR-0111)
        from .address import for_invited

        user.address = for_invited(getattr(user, "is_professional", False), relation)
        user.save(update_fields=["address"])
        # Inside the transaction: if the mail cannot be sent (mail server
        # unreachable), no account is left behind without an invitation.
        if send:
            send_invitation(request, user, sharer=sharer, relation=relation)
    return user


def _check_invitation(request, user, inviter) -> None:
    """ADR-0035: a professional invited by a person who shares is approved,
    unless the address looks like the person's own; the first sign-in is
    compared with the device of the invitation."""
    from . import review

    own = list(EmailAddress.objects.filter(user=inviter).values_list("email", flat=True)) + [inviter.email]
    user.invite_fingerprint = review.fingerprint(request)
    user.save(update_fields=["invite_fingerprint"])
    if review.similar_address(user.email, own):
        review.hold(user, review.SIMILAR_ADDRESS, request)


def send_invitation(request: HttpRequest, user, sharer: str = "", relation: str = "") -> None:
    """(Re-)send the invitation mail with a fresh set-password link."""
    # allauth reads the current request from a context variable (normally set
    # by its middleware); set it explicitly so this also works from the
    # management command, where there is no real request.
    with request_context(request):
        adapter = get_adapter()
        context = {
            "user": user,
            "invitation_url": invitation_url(request, user),
            "request": request,
            "sharer": sharer,
            "relation": relation,
            "professional": getattr(user, "is_professional", False),
        }
        adapter.send_mail(
            "accounts/email/share_invitation" if sharer else "accounts/email/invitation", user.email, context
        )


def invitation_url(request: HttpRequest, user) -> str:
    """A fresh set-password link of an invited account (valid as long as
    PASSWORD_RESET_TIMEOUT, single use: it expires once a password is set)."""
    with request_context(request):
        key = f"{user_pk_to_url_str(user)}-{default_token_generator.make_token(user)}"
        return get_adapter().get_reset_password_from_key_url(key)


def notify_share(request: HttpRequest, user, sharer: str, role_switch: bool = False) -> None:
    """Tell an existing account that someone shares data with it (no data in
    the mail, only who and where to look)."""
    from django.urls import reverse
    from django.utils import translation

    # in the recipient's language and form of address, not the sender's (I18N, ADR-0111)
    from .address import language_for

    with request_context(request), translation.override(language_for(user)):
        get_adapter().send_mail(
            "accounts/email/share_notice",
            user.mail_to,
            {
                "user": user,
                "sharer": sharer,
                "request": request,
                "role_switch": role_switch,
                "url": request.build_absolute_uri(reverse("care:index")),
            },
        )


def role_added(request: HttpRequest, login) -> None:
    """Tell the account one signs in with that it has a second role now (ADR-0154)."""
    from django.urls import reverse
    from django.utils import translation

    from .address import language_for

    with request_context(request), translation.override(language_for(login)):
        get_adapter().send_mail(
            "accounts/email/role_added",
            login.email,
            {"user": login, "request": request, "url": request.build_absolute_uri(reverse("profile_switch"))},
        )
