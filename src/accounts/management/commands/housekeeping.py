"""
Daily housekeeping on the accounts database (ADR-0013). Runs in its own
container as the owner role (like "migrate"):

* security log entries older than KINDLY_SECURITY_LOG_DAYS,
* audit log entries older than KINDLY_AUDIT_LOG_DAYS, operations log lines older than KINDLY_OPS_LOG_DAYS (ADR-0148),
* administration change history older than KINDLY_ADMIN_HISTORY_DAYS,
* expired sessions (Django keeps them otherwise),
* interrupted account deletions (ADR-0008),
* page images of beta reports older than 90 days (ADR-0074).

Import runs and uploads in the data database are removed by the worker, in
the context of each pseudonym (Row-Level Security).

    python manage.py housekeeping          # once
    python manage.py housekeeping --loop   # every 24 hours, until stopped

In the loop it also sends reminder emails every few minutes (ADR-0048).
"""

import logging
import signal
import threading
from datetime import timedelta

from allauth.usersessions.models import UserSession
from django.conf import settings
from django.contrib.admin.models import LogEntry
from django.contrib.sessions.models import Session
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from accounts.data import complete_account_deletions
from accounts.models import AuditEvent, SecurityEvent
from feedback.models import SNAPSHOT_DAYS, Feedback

logger = logging.getLogger("kindly.housekeeping")
REMINDER_SECONDS = 5 * 60
REPORT_TEXT_DAYS = 365


def waitlist_cleanup(now) -> int:
    from public.models import WaitlistEntry

    old = WaitlistEntry.objects.filter(confirmed_at__isnull=True, created_at__lt=now - timedelta(days=7))
    stale = WaitlistEntry.objects.filter(confirmed_at__lt=now - timedelta(days=365))
    return old.delete()[0] + stale.delete()[0]


def _ops_cleanup(now) -> int:
    from core.models import OpsEvent

    return OpsEvent.objects.filter(at__lt=now - timedelta(days=settings.KINDLY_OPS_LOG_DAYS)).delete()[0]


DATA_REQUEST_YEARS = 3
BACKUP_RUN_DAYS = 365


def _answered_requests(now) -> int:
    from accounts.models import DataRequest
    from accounts.privacy import add_months

    limit = add_months(timezone.localdate(now), -12 * DATA_REQUEST_YEARS)  # 29 February -> 28 February
    return DataRequest.objects.filter(
        status__in=[DataRequest.Status.DONE, DataRequest.Status.REFUSED], done_on__lt=limit
    ).delete()[0]


def _backup_runs(now) -> int:
    from accounts.models import BackupRun

    return BackupRun.objects.filter(at__lt=now - timedelta(days=BACKUP_RUN_DAYS)).delete()[0]


def _advisor_cleanup(now) -> int:
    """An outside advisor's sign-in (ADR-0191): expired tokens go, and clients that registered but never got in
    (or whose access was taken back) after a day."""
    from django.db.models import Exists, OuterRef
    from oauth2_provider.models import (
        clear_expired,
        get_access_token_model,
        get_application_model,
        get_refresh_token_model,
    )

    clear_expired()
    Application = get_application_model()
    live = Exists(get_refresh_token_model().objects.filter(application=OuterRef("pk"), revoked__isnull=True)) | Exists(
        get_access_token_model().objects.filter(application=OuterRef("pk"), expires__gt=now)
    )
    return Application.objects.filter(created__lt=now - timedelta(days=1)).exclude(live).delete()[0]


def run_once() -> dict:
    now = timezone.now()
    result = {
        "security_events": SecurityEvent.objects.filter(
            at__lt=now - timedelta(days=settings.KINDLY_SECURITY_LOG_DAYS)
        ).delete()[0],
        "audit_log": AuditEvent.objects.filter(at__lt=now - timedelta(days=settings.KINDLY_AUDIT_LOG_DAYS)).delete()[0],
        "operations_log": _ops_cleanup(now),
        "admin_history": LogEntry.objects.filter(
            action_time__lt=now - timedelta(days=settings.KINDLY_ADMIN_HISTORY_DAYS)
        ).delete()[0],
        "sessions": Session.objects.filter(expire_date__lt=now).delete()[0],
        # allauth's session list entries whose session no longer exists.
        "session_list": UserSession.objects.exclude(session_key__in=Session.objects.values("session_key")).delete()[0],
        "account_deletions": complete_account_deletions(),
        # ADR-0151: requests under the GDPR stay three years after the answer as proof (regular limitation period,
        # § 195 BGB); the noted backup runs one year.
        "data_requests": _answered_requests(now),
        "backup_runs": _backup_runs(now),
        # The waiting list (Zielgruppen Z0.4, ADR-0122): unconfirmed after a week, confirmed after a year.
        "waitlist": waitlist_cleanup(now),
        # Page images of reports from the beta (ADR-0074) may show health values.
        "report_images": Feedback.objects.filter(
            snapshot__isnull=False, created_at__lt=now - timedelta(days=SNAPSHOT_DAYS)
        ).update(snapshot=None),
        # DA-26: what someone wrote may tell of their health; a year after the report was dealt with it
        # goes, only kind, page and state stay (the issue is cleaned already, ADR-0074).
        "report_texts": Feedback.objects.filter(
            status__in=[Feedback.DONE, Feedback.DECLINED], created_at__lt=now - timedelta(days=REPORT_TEXT_DAYS)
        )
        .exclude(text="", note="")
        .update(text="", note="", user_agent=""),
    }
    result["advisor_clients"] = _advisor_cleanup(now)
    # Common model (ADR-0015): records still pending, e.g. after a mapper changed. The worker
    # does the work (DA-04, ADR-0113); the reminders below never wait for it (DA-19).
    from health.service import queue_remap

    result["remap_queued"] = queue_remap()
    # The weekly sums of use (Zielgruppen Z0.2, ADR-0122), once per week.
    from core.usage import queue_week

    result["usage_queued"] = queue_week()
    logger.info("housekeeping done %s", " ".join(f"{k}={v}" for k, v in result.items()))
    return result


class Command(BaseCommand):
    help = "Remove expired logs and sessions, finish interrupted account deletions."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true", help="repeat every 24 hours (reminders every 5 minutes)")

    def handle(self, *args, loop=False, **options):
        stop = threading.Event()
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stop.set())
        from accounts.exporting import notify_ready
        from reminders.mail import send_due

        last_daily = None
        while True:
            close_old_connections()
            if last_daily is None or timezone.now() - last_daily >= timedelta(hours=24):
                run_once()
                last_daily = timezone.now()
            try:
                send_due()
            except Exception:  # noqa: BLE001 - reminders must not stop the housekeeping
                logger.exception("sending reminders failed")
            from core.contributions import every_few_minutes

            for task in every_few_minutes:  # e.g. the evening mail for messages (ADR-0149)
                try:
                    task(timezone.now())
                except Exception:  # noqa: BLE001
                    logger.exception("housekeeping task failed")
            try:
                notify_ready()  # data exports the worker finished (ADR-0113)
            except Exception:  # noqa: BLE001
                logger.exception("export notices failed")
            if not loop or stop.wait(REMINDER_SECONDS):
                break
