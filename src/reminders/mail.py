"""
Reminders by email (ADR-0048), sent by the housekeeping service (it alone
knows both the accounts and, per pseudonym, the data). One email per person
and run at most, for occurrences that came due in the last half hour and
are neither done nor already mailed. The email says only that something is
due, never what: an inbox is not a safe place for health data.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.utils import timezone, translation

from core.rls import subject_context

from .models import MAILED, Reminder
from .service import mark, occurrences

logger = logging.getLogger("kindly.reminders")
WINDOW = timedelta(minutes=30)


def _base_url() -> str:
    origins = getattr(settings, "CSRF_TRUSTED_ORIGINS", [])
    return origins[0] if origins else ""


def send_due(now=None) -> int:
    from django.contrib.auth import get_user_model
    from django.core.mail import send_mail
    from django.template.loader import render_to_string

    from core.address import language_for
    from core.profile import zone

    moment = now or timezone.now()
    sent = 0
    people = get_user_model().objects.filter(
        is_active=True, account_type="person", deletion_requested_at__isnull=True, reminder_mail=True
    )  # the switch in the notification settings (ADR-0149)
    for user in people.exclude(subject_id=None):
        with subject_context(user.subject_id):
            if not Reminder.objects.filter(
                subject_id=user.subject_id, by_email=True, active=True, module_paused=False
            ).exists():
                continue
            # The person's own clock (DA-19): 08:00 is 08:00 where they live.
            with timezone.override(zone(user.subject_id)):
                local = timezone.localtime(moment)
                start = local - WINDOW
                earliest = (
                    start.strftime("%H:%M") if start.date() == local.date() else "00:00"
                )  # not back over midnight
                waiting = [
                    o
                    for o in occurrences(user.subject_id, local.date(), local)
                    if o["reminder"].by_email
                    and o["due"]
                    and o["state"] == "open"
                    and not o["mailed"]
                    and o["time"] >= earliest
                ]
            if not waiting:
                continue
            # At most once (KON-08 b): marked before the email goes out. Should sending fail, this
            # reminder gets no email, rather than one every five minutes.
            for o in waiting:
                mark(user.subject_id, o["uid"], o["day"], o["time"], MAILED)
        with translation.override(language_for(user)):  # language and form of address (ADR-0111)
            context = {"user": user, "url": _base_url() + "/", "count": len(waiting)}
            subject = render_to_string("reminders/email/due_subject.txt", context).strip()
            send_mail(
                subject,
                render_to_string("reminders/email/due_message.txt", context),
                settings.DEFAULT_FROM_EMAIL,
                [user.mail_to],
            )
        sent += 1
    if sent:
        logger.info("reminder emails sent=%s", sent)
    return sent
