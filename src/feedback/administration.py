"""
Reports from the beta in kindly's administration (ADR-0074): list, read,
sort, note what happens with them. The page image is shown in a sandboxed
frame: no scripts, no requests outside kindly, no forms (see ``snapshot``).
"""

from __future__ import annotations

import gzip
from urllib.parse import urlencode

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.admin.models import CHANGE
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.csp import CSP
from django.utils.translation import gettext as _
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.csp import csp_override

from core.administration import administration, paginate, tabs
from core.administration import history as log

from .models import Feedback


class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ["status", "kind", "issue", "note"]
        widgets = {"note": forms.Textarea(attrs={"rows": 3})}


@administration("feedback.view_feedback")
def inbox(request):
    status = request.GET.get("status", "open")
    reports = Feedback.objects.select_related("user").defer("snapshot")
    if status == "open":
        reports = reports.filter(status__in=[Feedback.NEW, Feedback.PLANNED])
    elif status in dict(Feedback.STATES):
        reports = reports.filter(status=status)
    if request.GET.get("user", "").isdigit():  # the reports of one account (from the user list)
        reports = reports.filter(user_id=int(request.GET["user"]))
    options = (
        [("open", _("open"), Feedback.objects.filter(status__in=[Feedback.NEW, Feedback.PLANNED]).count())]
        + [(key, label, Feedback.objects.filter(status=key).count()) for key, label in Feedback.STATES]
        + [("all", _("all"), Feedback.objects.count())]
    )
    listed = paginate(request, reports)
    page = list(listed["page_obj"].object_list)
    for r in page:
        r.page_name = page_name(r.path)
    return render(
        request,
        "administration/feedback.html",
        {"reports": page, **listed, "status": status, "tabs": tabs(request, "status", options, status)},
    )


def page_name(path: str) -> str:
    """The name of a page of the person's side for a path (AP7.1), from the register of the navigation; "" when it is
    no known page (the path is shown then)."""
    from core.contributions import page_title

    return page_title((path or "").split("?")[0]) if path else ""


@administration("feedback.view_feedback")
@csp_override({**settings.SECURE_CSP, "frame-src": [CSP.SELF]})  # only here: the frame with the page image
def detail(request, pk):
    report = get_object_or_404(Feedback.objects.select_related("user").defer("snapshot"), pk=pk)
    if request.method == "GET":
        from core.administration import viewed

        viewed(request, f"feedback:{pk}")  # ADR-0148: reports can tell of a person's health
    form = FeedbackForm(request.POST or None, instance=report)
    if request.method == "POST":
        if not request.user.has_perm("feedback.change_feedback"):
            return HttpResponse(status=403)
        if form.is_valid():
            form.save()
            log(request, report, CHANGE, "report updated")
            messages.success(request, _("Saved."))
            return redirect("administration:feedback_detail", pk)
    has_snapshot = Feedback.objects.filter(pk=pk, snapshot__isnull=False).exists()
    return render(
        request,
        "administration/feedback_detail.html",
        {
            "report": report,
            "form": form,
            "has_snapshot": has_snapshot,
            "width": _width(report.viewport),
            "issue_new": issue_url(report),
            "issue_base": settings.KINDLY_ISSUE_URL.rsplit("/new", 1)[0],
        },
    )


def issue_url(report) -> str:
    """A new issue in the operator's issue tracker (KINDLY_ISSUE_URL; empty: none), pre-filled in the browser of the administration
    (ADR-0074): the message and the technical facts, never who sent it or
    the page image. The admin cleans the text before saving it; nothing is
    sent from kindly itself."""
    if not settings.KINDLY_ISSUE_URL:
        return ""
    first = report.text.strip().splitlines()[0] if report.text.strip() else ""
    title = first if len(first) <= 80 else first[:79] + "…"
    kind = f"\nArt: {report.get_kind_display()}" if report.kind else ""
    body = (
        f"{report.text[:1500]}\n\n---\n"
        f"kindly-Rückmeldung #{report.pk} vom {report.created_at:%d.%m.%Y}\n"
        f"Seite: `{report.path or '-'}`\n"
        f"Fenster: {report.viewport or '-'}{' (einfache Ansicht)' if report.simple else ''}\n"
        f"Browser: {report.user_agent or '-'}\n"
        f"Version: {report.version or '-'}{kind}\n"
    )
    return f"{settings.KINDLY_ISSUE_URL}?{urlencode({'title': title, 'body': body})}"


def _width(viewport: str) -> int:
    try:
        return max(320, min(int(viewport.split("x")[0]), 2560))
    except (ValueError, IndexError):
        return 1280


# What the page image may do when shown: nothing but show itself. "sandbox"
# without allow-scripts / allow-same-origin: no scripts, its own origin
# (no cookies), no forms, no navigation of the administration page.
SNAPSHOT_CSP = (
    "sandbox; default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "font-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'"
)


@administration("feedback.view_feedback")
@xframe_options_sameorigin
def snapshot(request, pk):
    data = Feedback.objects.filter(pk=pk).values_list("snapshot", flat=True).first()
    if not data:
        raise Http404
    from core.administration import viewed

    viewed(request, f"feedback:{pk}", "page image")  # it can show health values (ADR-0074)
    response = HttpResponse(gzip.decompress(bytes(data)), content_type="text/html; charset=utf-8")
    response["Content-Security-Policy"] = SNAPSHOT_CSP
    response["Cache-Control"] = "no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response
