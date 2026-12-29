"""
The state of the system for the administration's overview (ADR-0151): what would otherwise only be noticed when
it is too late. Nothing here is about a person.

* **Release:** which version runs, since when (``Release``, written after every migrate).
* **Backups:** the last run of deploy/backup.sh and the last copy off the host (``BackupRun``, written by
  ``manage.py record_backup``). The backup itself never passes through the application.
* **Certificate:** the web process asks the site's own web server (Caddy, ``KINDLY_TLS_CHECK``) for its certificate
  and reads when it runs out. The web process has no internet access; it does not need it for this.
* **Space:** used share of the disk the containers live on, the size of both databases.
* **Deadlines:** what runs out and has to be renewed by hand (client secrets at providers, the domain ...).
* **Consent:** how many persons agreed to the current version of the privacy notice (ADR-0103).
* **Privacy:** requests under the GDPR coming due, breaches whose 72 hours run.

``warnings`` gathers what needs doing, for the overview and the menu (accounts.attention, ADR-0152).
"""

from __future__ import annotations

import logging
import shutil
import socket
import ssl
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import DatabaseError, connections
from django.utils import timezone

logger = logging.getLogger("kindly.system")
CERT_WARN_DAYS = 14  # Caddy renews 30 days before; still not renewed 14 days before means it cannot
# Caddy's own CA (kindly-dev, staging) issues certificates for a few hours and renews them after two thirds: a
# short certificate is warned about only when less than a sixth of its lifetime is left.
CERT_SHORT_SHARE = 6
CERT_CACHE_SECONDS = 3600
CERT_ERROR_CACHE_SECONDS = 600
DUE_SOON_DAYS = 7


# --- Worker --------------------------------------------------------------------------------------------------------


def worker_status() -> dict:
    """Status tile: no subject, no health data (sources.housekeeping)."""
    from sources.models import WorkerDay, WorkerStatus

    status = WorkerStatus.objects.filter(pk=1).first()
    today = timezone.localdate()
    days = {d.day: d for d in WorkerDay.objects.filter(day__gte=today - timedelta(days=1))}
    seen = status.seen_at if status else None
    return {
        "seen_at": seen,
        "ok": seen is not None and timezone.now() - seen < timedelta(minutes=5),
        "uploads_waiting": status.uploads_waiting if status else 0,
        "today": days.get(today),
        "yesterday": days.get(today - timedelta(days=1)),
    }


# --- Release ---------------------------------------------------------------------------------------------------------


def note_release(using="default", **kwargs) -> None:
    """post_migrate: the version that runs from now on, the first time it is seen."""
    if using != "default":
        return
    from .models import Release

    try:
        Release.objects.get_or_create(version=str(settings.KINDLY_VERSION)[:40])
    except DatabaseError:  # e.g. the table does not exist yet while migrating backwards
        logger.warning("release not noted")


def release() -> dict:
    from .models import Release

    found = Release.objects.filter(version=str(settings.KINDLY_VERSION)[:40]).first()
    return {
        "version": settings.KINDLY_VERSION,
        "since": found.first_seen if found else None,
        "before": list(Release.objects.exclude(version=settings.KINDLY_VERSION)[:3]),
    }


# --- Backups ---------------------------------------------------------------------------------------------------------


def backups(now=None) -> dict:
    from .models import BackupRun

    now = now or timezone.now()
    last_ok = BackupRun.objects.filter(kind="backup", ok=True).first()
    failed = BackupRun.objects.filter(kind="backup", ok=False)
    if last_ok:
        failed = failed.filter(at__gt=last_ok.at)
    offsite = BackupRun.objects.filter(kind="offsite", ok=True).first()
    hours = settings.KINDLY_BACKUP_MAX_HOURS
    expected = hours > 0
    stale = expected and (last_ok is None or now - last_ok.at > timedelta(hours=hours))
    # A copy off the host is not set up yet (docs/betrieb.md): warned about only once one has been noted.
    offsite_stale = expected and offsite is not None and now - offsite.at > timedelta(hours=hours)
    return {
        "expected": expected,
        "last_ok": last_ok,
        "failed_since": failed.count(),
        "last_failed": failed.first(),
        "offsite": offsite,
        "stale": stale,
        "offsite_stale": offsite_stale,
        "max_hours": hours,
    }


def record_backup(ok: bool, size_bytes: int | None = None, version: str = "", kind: str = "backup"):
    from .models import BackupRun

    return BackupRun.objects.create(ok=ok, size_bytes=size_bytes, version=version[:40], kind=kind)


# --- Certificate -----------------------------------------------------------------------------------------------------


def _fetch_certificate(address: str, server_name: str):
    """The certificate the web server shows for the site's name; not verified (it may be one of Caddy's own CA on
    kindly-dev): only its end date is read."""
    from cryptography import x509

    host, _sep, port = address.rpartition(":")
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    with socket.create_connection((host, int(port)), timeout=3) as raw:
        with context.wrap_socket(raw, server_hostname=server_name or None) as tls:
            der = tls.getpeercert(binary_form=True)
    cert = x509.load_der_x509_certificate(der)
    return cert.not_valid_before_utc, cert.not_valid_after_utc


def certificate(now=None) -> dict | None:
    """{"not_after", "days", "warn"} or {"error"}; None if not checked here. Cached for an hour."""
    address = settings.KINDLY_TLS_CHECK
    if not address:
        return None
    now = now or timezone.now()
    found = cache.get("kindly:certificate")
    if found is None:
        name = next((h for h in settings.ALLOWED_HOSTS if h and h != "*" and not h.startswith(".")), "")
        try:
            not_before, not_after = _fetch_certificate(address, name)
            found = {"not_before": not_before, "not_after": not_after}
            cache.set("kindly:certificate", found, CERT_CACHE_SECONDS)
        except (OSError, ValueError) as exc:
            found = {"error": type(exc).__name__}
            cache.set("kindly:certificate", found, CERT_ERROR_CACHE_SECONDS)
    if "not_after" in found:
        left = found["not_after"] - now
        lifetime = found["not_after"] - found["not_before"]
        limit = min(timedelta(days=CERT_WARN_DAYS), lifetime / CERT_SHORT_SHARE)
        return {
            "not_after": found["not_after"],
            "days": left.days,
            "warn": left < limit,
            "short": lifetime < timedelta(days=CERT_WARN_DAYS),
        }
    return {"error": found["error"], "warn": False}


# --- Space -----------------------------------------------------------------------------------------------------------


def disk() -> dict:
    try:
        usage = shutil.disk_usage("/")
    except OSError:
        return {"disk_percent": None}
    percent = round(usage.used * 100 / usage.total) if usage.total else 0
    return {
        "disk_total": usage.total,
        "disk_free": usage.free,
        "disk_percent": percent,
        "disk_warn": percent >= settings.KINDLY_DISK_WARN_PERCENT,
    }


def space() -> dict:
    result = {"databases": {}, **disk()}
    for alias, label in (("default", "accounts"), ("data", "data")):
        try:
            with connections[alias].cursor() as cursor:
                cursor.execute("SELECT pg_database_size(current_database())")
                result["databases"][label] = cursor.fetchone()[0]
        except (DatabaseError, KeyError):
            result["databases"][label] = None
    return result


# --- Deadlines, consent, privacy -------------------------------------------------------------------------------------


def deadlines(today=None) -> list:
    from .models import Deadline

    today = today or timezone.localdate()
    rows = []
    for d in Deadline.objects.all():
        left = (d.due - today).days
        rows.append({"deadline": d, "left": left, "warn": left <= d.warn_days, "over": left < 0})
    return rows


def consent() -> dict:
    from .legal import CONSENT_VERSION
    from .models import PERSON, User

    persons = User.objects.filter(account_type=PERSON, is_active=True, deletion_requested_at__isnull=True)
    current = persons.filter(health_consent_version=CONSENT_VERSION).count()
    never = persons.filter(health_consent_version="").count()
    return {
        "version": CONSENT_VERSION,
        "current": current,
        "earlier": persons.count() - current - never,
        "never": never,
        "total": persons.count(),
    }


def privacy(today=None, now=None) -> dict:
    from .models import Breach, DataRequest

    today = today or timezone.localdate()
    now = now or timezone.now()
    open_requests = [
        r for r in DataRequest.objects.filter(status__in=[DataRequest.Status.OPEN, DataRequest.Status.EXTENDED])
    ]
    overdue = [r for r in open_requests if r.due < today]
    soon = [r for r in open_requests if today <= r.due <= today + timedelta(days=DUE_SOON_DAYS)]
    unreported = [
        b for b in Breach.objects.filter(closed=False, reported_at__isnull=True).exclude(risk=Breach.Risk.UNLIKELY)
    ]
    return {
        "open": len(open_requests),
        "overdue": len(overdue),
        "soon": len(soon),
        "breaches_unreported": unreported,
        "breach_hours_left": min(((b.report_by - now).total_seconds() / 3600 for b in unreported), default=None),
    }


def warnings(user, today=None, now=None) -> list:
    """What needs doing, as accounts.attention.Item (ADR-0152): "now" for what has to be dealt with at once, "soon"
    for what comes up. Each item names the entry of the menu it belongs to; accounts.attention shows it only to an
    account that may open that entry."""
    from django.urls import reverse
    from django.utils.translation import gettext as _
    from django.utils.translation import ngettext

    from .attention import NOW, SOON, Item

    today = today or timezone.localdate()
    now = now or timezone.now()
    system_url = reverse("administration:system")
    found = []
    b = backups(now)
    if b["stale"]:
        found.append(
            Item(
                NOW,
                _("No backup for more than %(hours)d hours.") % {"hours": b["max_hours"]},
                system_url + "#backups",
                "system",
            )
        )
    elif b["failed_since"]:
        found.append(Item(NOW, _("The last backup failed."), system_url + "#backups", "system"))
    if b["offsite_stale"]:
        found.append(
            Item(
                SOON,
                _("The backups have not been copied off the server for more than %(hours)d hours.")
                % {"hours": b["max_hours"]},
                system_url + "#backups",
                "system",
            )
        )
    cert = certificate(now)
    if cert and cert.get("warn"):
        found.append(
            Item(
                NOW,
                _("The certificate of the site runs out in %(days)d days.") % {"days": cert["days"]},
                system_url + "#certificate",
                "system",
            )
        )
    room = disk()
    if room.get("disk_warn"):
        found.append(
            Item(
                SOON,
                _("The disk is %(percent)d %% full.") % {"percent": room["disk_percent"]},
                system_url + "#space",
                "system",
            )
        )
    for row in deadlines(today):
        if row["warn"]:
            d = row["deadline"]
            text = (
                _("Ran out: %(what)s")
                if row["over"]
                else ngettext("%(what)s runs out in %(days)d day.", "%(what)s runs out in %(days)d days.", row["left"])
            ) % {"what": d.name, "days": row["left"]}
            found.append(Item(deadline_level(row["left"]), text, system_url + "#deadlines", "system"))
    if user.has_perm("accounts.view_datarequest") or user.has_perm("accounts.view_breach"):
        p = privacy(today, now)
        privacy_url = reverse("administration:privacy")
        if p["overdue"] and user.has_perm("accounts.view_datarequest"):
            found.append(
                Item(
                    NOW,
                    ngettext(
                        "%(n)d request under the GDPR is overdue.",
                        "%(n)d requests under the GDPR are overdue.",
                        p["overdue"],
                    )
                    % {"n": p["overdue"]},
                    privacy_url + "#requests",
                    "privacy",
                    p["overdue"],
                )
            )
        if p["soon"] and user.has_perm("accounts.view_datarequest"):
            found.append(
                Item(
                    SOON,
                    ngettext(
                        "%(n)d request under the GDPR is due within a week.",
                        "%(n)d requests under the GDPR are due within a week.",
                        p["soon"],
                    )
                    % {"n": p["soon"]},
                    privacy_url + "#requests",
                    "privacy",
                    p["soon"],
                )
            )
        if p["breaches_unreported"] and user.has_perm("accounts.view_breach"):
            hours = p["breach_hours_left"]
            text = (
                _("A data breach is not reported yet; the 72 hours are over.")
                if hours < 0
                else _("A data breach is not reported yet: %(hours)d hours left.") % {"hours": hours}
            )
            found.append(Item(NOW, text, privacy_url + "#breaches", "privacy", len(p["breaches_unreported"])))
    return found


def deadline_level(left: int) -> str:
    """A deadline is "now" from a week before (and when it ran out), "soon" in its warning time before (AP5)."""
    from .attention import NOW, SOON

    return NOW if left < DUE_SOON_DAYS else SOON


# --- Roles for a time ------------------------------------------------------------------------------------------------


def expire_roles(now=None) -> int:
    """Take away roles whose day is over (ADR-0151); noted in the security log, the audit log and on the account's
    change history page through the security log. Returns the number taken away."""
    from django.db import transaction

    from . import audit, audit_log
    from .models import RoleExpiry

    today = timezone.localdate(now or timezone.now())
    taken = 0
    for expiry in RoleExpiry.objects.filter(until__lt=today).select_related("user", "group"):
        with transaction.atomic():
            user, group = expiry.user, expiry.group
            had = user.groups.filter(pk=group.pk).exists()
            user.groups.remove(group)
            expiry.delete()
        if had:
            taken += 1
            detail = f"role {group.name} ended on {expiry.until.isoformat()}"
            audit.record(None, "roles_changed", user, detail=detail)
            # Rights are read anew with every request: they go at once, without ending the sessions.
            audit_log.write("changed", f"user:{user.pk}", detail, actor_name="housekeeping")
    return taken
