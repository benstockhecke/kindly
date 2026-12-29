"""Closing an announcement (ADR-0146)."""

from __future__ import annotations

from django.shortcuts import get_object_or_404, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Announcement
from .service import close


@require_POST
def dismiss(request, pk):
    close(request, get_object_or_404(Announcement, pk=pk))
    target = request.POST.get("next") or "/"
    if not url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        target = "/"
    return redirect(target)
