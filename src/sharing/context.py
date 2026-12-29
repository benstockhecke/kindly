"""
Viewing another person's shared data (ADR-0014).

Outside ``viewing(...)`` every query sees only the signed-in person's own
data, exactly as before sharing existed: export, deletion and status pages
can never pick up someone else's rows. Inside, the database additionally
lets through the rows of ``grantor`` whose areas are shared with the current
subject by an active share (policy ``shared_read``, migration 0002).
"""

from contextlib import contextmanager

from django.db import DatabaseError, connections, transaction
from django.utils.crypto import salted_hmac

from core.rls import _value
from core.routers import DATABASE

SETTING = "kindly.viewing_subject_id"


@contextmanager
def viewing(grantor_subject_id):
    with transaction.atomic(using=DATABASE):
        with connections[DATABASE].cursor() as cursor:
            cursor.execute("SELECT set_config(%s, %s, true)", [SETTING, _value(grantor_subject_id)])
        try:
            yield
        finally:
            with connections[DATABASE].cursor() as cursor:
                cursor.execute("SELECT set_config(%s, '', true)", [SETTING])


def email_hmac(email: str) -> str:
    """Keyed hash of an email address (Django's secret key); the address
    itself never enters the data database."""
    return salted_hmac("kindly.sharing.grantee", email.strip().lower(), algorithm="sha256").hexdigest()


def claim_shares(user) -> int:
    """Attach shares addressed to the user's confirmed email addresses to
    their pseudonym. Runs on sign-in and when they open "shared with me"."""
    from allauth.account.models import EmailAddress

    from core.rls import subject_context

    from .domains import PROFESSIONAL_ROLES, RELATIVE_ROLES
    from .models import Share

    # Only the account a share is meant for takes it (ADR-0153): a professional account the shares to
    # professionals, a relative account those to a caring relative; a personal account none (people do not see
    # each other's data).
    roles = (
        PROFESSIONAL_ROLES
        if getattr(user, "is_professional", False)
        else RELATIVE_ROLES
        if getattr(user, "is_relative", False)
        else frozenset()
    )
    if not roles:
        return 0
    # a profile has no address of its own: the addresses of its sign-in (ADR-0154)
    owner = user.login_id or user.pk
    hmacs = [
        email_hmac(e) for e in EmailAddress.objects.filter(user_id=owner, verified=True).values_list("email", flat=True)
    ]
    if not hmacs:
        return 0
    with subject_context(user.subject_id):
        with connections[DATABASE].cursor() as cursor:
            cursor.execute("SELECT set_config('kindly.claim_hmacs', %s, true)", [",".join(hmacs)])
        claimed = Share.objects.filter(grantee__isnull=True, grantee_hmac__in=hmacs, role__in=roles).update(
            grantee_id=user.subject_id
        )
        with connections[DATABASE].cursor() as cursor:
            cursor.execute("SELECT set_config('kindly.claim_hmacs', '', true)")
    return claimed


@contextmanager
def guest_viewing(token_hash: str, share_id=None, grantor_subject_id=None):
    """A guest with a link (ADR-0033): ``token_hash`` alone makes the share
    row visible (to check the access code); with ``share_id`` and
    ``grantor_subject_id``, after the code was right, the shared data too.
    Only the database policies of migration 0005 decide what is readable."""
    values = {
        "kindly.link_token": token_hash,
        "kindly.guest_share_id": str(share_id or ""),
        SETTING: _value(grantor_subject_id) if grantor_subject_id else "",
    }
    with transaction.atomic(using=DATABASE):
        with connections[DATABASE].cursor() as cursor:
            for name, value in values.items():
                cursor.execute("SELECT set_config(%s, %s, true)", [name, value])
        try:
            yield
        finally:
            # The settings are local to this transaction anyway; after an
            # error the transaction is rolled back and there is nothing to reset.
            try:
                with connections[DATABASE].cursor() as cursor:
                    for name in values:
                        cursor.execute("SELECT set_config(%s, '', true)", [name])
            except DatabaseError:
                pass
