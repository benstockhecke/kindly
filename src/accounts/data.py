"""
Export and deletion of a user's own data (requirements: account deletion and
JSON export; acceptance criteria 3 and 8).

The account part comes from the accounts database, built in the web process
(``account_part``); the health data from the data database, with the
Row-Level Security context of the user's pseudonym, written by the worker
(accounts.exporting, ADR-0113). Credentials are never exported: neither role
reads them for the export (ADR-0006).
"""

from __future__ import annotations

import base64
from datetime import timedelta

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.usersessions.models import UserSession
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

EXPORT_FORMAT = "kindly-export/2"  # a ZIP with one file per section (ADR-0113)


def account_part(user) -> dict:
    """What the accounts database holds about the user, except secrets: built
    in the web process when the export is asked for (the worker cannot reach
    the accounts database). Apps with tables there add their sections
    (core.contributions.export_account)."""
    from core.contributions import export_account

    from .models import AccountNote, DataRequest, ProfilePicture, SecurityEvent

    picture = ProfilePicture.objects.filter(user=user).first()
    data = {
        "format": EXPORT_FORMAT,
        "exported_at": timezone.now(),
        "account": {
            "email": user.email,
            "name": user.first_name,
            "full_name": user.official_name,
            "profile_picture": (
                f"data:{picture.content_type};base64,{base64.b64encode(bytes(picture.data)).decode()}"
                if picture
                else None
            ),
            "language": user.language,
            "address": user.address,
            "date_joined": user.date_joined,
            "last_login": user.last_login,
            "email_addresses": list(EmailAddress.objects.filter(user=user).values("email", "verified", "primary")),
            # Which second factors exist, never their secrets.
            "mfa": list(Authenticator.objects.filter(user=user).values("type", "created_at", "last_used_at")),
            # all further profile fields (test of 2026-12-07, DB-01)
            "kind_of_account": user.account_type,
            "profession": user.profession,
            "organisation": user.organisation,
            "practice_contact": {
                "phone": user.practice_phone,
                "email": user.practice_email,
                "address": user.practice_address,
                "can_be_found": user.listed,
            },
            "review": {"state": user.review, "reason": user.review_note},
            "view": user.view_mode,
            "menu": user.nav_layout,
            "consent_to_health_data": {"version": user.health_consent_version, "at": user.health_consent_at},
            "practices": list(
                user.practices.order_by("invited_at").values(
                    "practice__name", "practice__address", "practice__phone", "admin", "accepted", "invited_at"
                )
            ),
        },
        # Art. 15 GDPR covers records about the person too (DB-02): the last 12 months of the security log
        # and the sessions, as the settings pages show them.
        "security_log": list(
            SecurityEvent.objects.filter(user=user, at__gte=timezone.now() - timedelta(days=365))
            .order_by("at")
            .values("at", "kind", "ip", "user_agent", "detail")
        ),
        "sessions": list(
            UserSession.objects.filter(user=user)
            .order_by("created_at")
            .values("created_at", "last_seen_at", "ip", "user_agent")
        ),
        # ADR-0151: what the administration noted on the account, and requests under the GDPR it dealt with.
        "administration_notes": list(AccountNote.objects.filter(user=user).order_by("at").values("at", "text")),
        "requests_under_the_gdpr": list(
            DataRequest.objects.filter(user=user)
            .order_by("received")
            .values("kind", "received", "channel", "status", "done_on", "note")
        ),
    }
    for key, section in export_account.items():
        data[key] = section(user)
    return data


def export_user_data(user) -> dict:
    """Everything kindly stores about the user, except secrets, as one
    dictionary: the same archive the worker writes, built in memory (for
    tests and checks; in the person's Row-Level Security context)."""
    import io
    from types import SimpleNamespace

    from .exporting import read_archive, write_archive

    out = io.BytesIO()
    write_archive(out, account_part(user), SimpleNamespace(subject_id=user.subject_id))
    return read_archive(out.getvalue())


def delete_account(user) -> None:
    """Delete the account and everything belonging to it (ADR-0008).

    1. Accounts database: mark the deletion, lock the account and end its
       sessions on all devices. From here on the account is unusable, even
       if a later step fails.
    2. Data database: delete the pseudonym; PostgreSQL deletes all of its
       data with it (accounts.signals.delete_subject, run by step 3).
    3. Accounts database: delete the account; allauth's tables follow
       through Django's own cascade.

    If step 2 or 3 fails, ``complete_account_deletions`` finishes the job.
    """
    with transaction.atomic():
        user.deletion_requested_at = timezone.now()
        user.is_active = False
        user.save(update_fields=["deletion_requested_at", "is_active"])
        for session in UserSession.objects.filter(user=user):
            session.end()
    finish_deletion(user)


def finish_deletion(user) -> None:
    with transaction.atomic():
        user.delete()


def complete_account_deletions() -> int:
    """Finish deletions that were requested but did not complete."""
    pending = list(get_user_model().objects.filter(deletion_requested_at__isnull=False))
    for user in pending:
        finish_deletion(user)
    return len(pending)
