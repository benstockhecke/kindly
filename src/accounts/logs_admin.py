"""
"Logs" in the administration (ADR-0148): the security log (sign-ins and account changes, ADR-0013), the audit log
(what the administration did and looked at) and the operations log (synchronisation, jobs, mails, the assistant,
errors and slow pages - for kindly's quality, without any person).
"""

from __future__ import annotations

from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.db import connections
from django.shortcuts import render
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.administration import administration, paginate, tabs

from . import admin_nav
from .audit_log import verify
from .models import AuditEvent

PERIODS = {"1": (_("24 hours"), 1), "7": (_("7 days"), 7), "30": (_("30 days"), 30), "90": (_("90 days"), 90)}
KINDS = {
    "sync": _("Synchronisation"),
    "verify": _("Connecting a source"),
    "upload": _("File import"),
    "job": _("Background jobs"),
    "mail": _("Mails"),
    "assistant": _("Assistant"),
    "error": _("Errors"),
    "slow": _("Slow pages"),
}
ACTIONS = {"added": _("added"), "changed": _("changed"), "deleted": _("deleted"), "viewed": _("viewed")}


@administration()
def logs(request):
    user = request.user
    if not admin_nav.ENTRIES["logs"].allowed(user):
        raise PermissionDenied  # without any of the three rights the page would be empty (ADR-0152)
    return render(
        request,
        "administration/logs.html",
        {
            "may_security": user.has_perm("accounts.view_securityevent"),
            "may_audit": user.has_perm("accounts.view_auditevent"),
            "may_ops": user.has_perm("core.view_opsevent"),
        },
    )


@administration("accounts.view_auditevent")
def audit(request):
    entries = AuditEvent.objects.all()
    query, action = request.GET.get("q", "").strip(), request.GET.get("action", "")
    if query:
        from django.db.models import Q

        entries = entries.filter(Q(actor__icontains=query) | Q(target__icontains=query) | Q(detail__icontains=query))
    if action in ACTIONS:
        entries = entries.filter(action=action)
    chain = verify() if request.GET.get("verify") else None
    listed = paginate(request, entries.order_by("-id"))
    return render(
        request,
        "administration/logs_audit.html",
        {
            "entries": [(e, ACTIONS.get(e.action, e.action)) for e in listed["page_obj"].object_list],
            **listed,
            "query": query,
            "action": action,
            "actions": ACTIONS,
            "chain": chain,
            "tabs": tabs(
                request,
                "action",
                [("", _("all"), None), *((k, v, None) for k, v in ACTIONS.items())],
                action if action in ACTIONS else "",
            ),
        },
    )


SUMMARY = """
SELECT kind, count(*), count(*) FILTER (WHERE status = 'failed'),
       percentile_cont(0.5) WITHIN GROUP (ORDER BY duration_ms), percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms)
FROM ops_event WHERE at >= %s GROUP BY kind
"""
BY_NAME = """
SELECT kind, name, count(*), count(*) FILTER (WHERE status = 'failed'),
       percentile_cont(0.5) WITHIN GROUP (ORDER BY duration_ms), max(at) FILTER (WHERE status = 'failed')
FROM ops_event WHERE at >= %s AND (%s = '' OR kind = %s) GROUP BY kind, name
ORDER BY count(*) FILTER (WHERE status = 'failed') DESC, count(*) DESC LIMIT 40
"""
CODES = """
SELECT kind, name, code, count(*), max(at) FROM ops_event
WHERE at >= %s AND status = 'failed' AND (%s = '' OR kind = %s) GROUP BY kind, name, code
ORDER BY count(*) DESC LIMIT 30
"""


def _rate(failed, total):
    return round(100 * failed / total, 1) if total else 0


@administration("core.view_opsevent")
def operations(request):
    period = request.GET.get("period", "7")
    period = period if period in PERIODS else "7"
    kind = request.GET.get("kind", "")
    kind = kind if kind in KINDS else ""
    since = timezone.now() - timedelta(days=PERIODS[period][1])
    with connections["data"].cursor() as cursor:
        cursor.execute(SUMMARY, [since])
        summary = {
            k: {"kind": k, "name": KINDS.get(k, k), "total": t, "failed": f, "rate": _rate(f, t), "median": m, "p95": p}
            for k, t, f, m, p in cursor.fetchall()
        }
        cursor.execute(BY_NAME, [since, kind, kind])
        names = [
            {
                "kind": KINDS.get(k, k),
                "name": n,
                "total": t,
                "failed": f,
                "rate": _rate(f, t),
                "median": m,
                "last_failed": last,
            }
            for k, n, t, f, m, last in cursor.fetchall()
        ]
        cursor.execute(CODES, [since, kind, kind])
        codes = [
            {"kind": KINDS.get(k, k), "name": n, "code": c or "–", "count": cnt, "last": last}
            for k, n, c, cnt, last in cursor.fetchall()
        ]
    return render(
        request,
        "administration/logs_operations.html",
        {
            "summary": [
                summary.get(k)
                or {"kind": k, "name": v, "total": 0, "failed": 0, "rate": 0, "median": None, "p95": None}
                for k, v in KINDS.items()
            ],
            "names": names,
            "codes": codes,
            "periods": PERIODS,
            "period": period,
            "kinds": KINDS,
            "kind": kind,
            "tabs": tabs(request, "period", [(k, v[0], None) for k, v in PERIODS.items()], period),
        },
    )
