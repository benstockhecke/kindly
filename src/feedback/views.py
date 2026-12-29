"""
Receiving a report from the beta banner (ADR-0074). The browser sends the
text, a few facts about the page and, if the person agreed, the page image
as a gzip file (feedback.js).
"""

from __future__ import annotations

import gzip
import zlib
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Feedback

MAX_SNAPSHOT = 3 * 1024 * 1024  # compressed
MAX_SNAPSHOT_HTML = 15 * 1024 * 1024  # uncompressed
PER_DAY = 30


def _snapshot(upload) -> bytes | None:
    """The uploaded page image, stored gzip-compressed; None if unusable."""
    if upload is None or upload.size > MAX_SNAPSHOT:
        return None
    data = upload.read()
    if data[:2] != b"\x1f\x8b":  # sent uncompressed (old browser)
        return gzip.compress(data[:MAX_SNAPSHOT_HTML])
    try:
        # Check that it unpacks to a sensible size (no zip bomb).
        decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
        decompressor.decompress(data, MAX_SNAPSHOT_HTML + 1)
        if decompressor.unconsumed_tail:
            return None
    except zlib.error:
        return None
    return data


@login_required
@require_POST
def submit(request):
    text = request.POST.get("text", "").strip()
    if len(text) < 2:
        return JsonResponse({"ok": False, "error": "empty"}, status=400)
    since = timezone.now() - timedelta(days=1)
    if Feedback.objects.filter(user=request.user, created_at__gte=since).count() >= PER_DAY:
        return JsonResponse({"ok": False, "error": "too_many"}, status=429)
    try:
        scroll = max(0, min(int(request.POST.get("scroll", 0)), 10**6))
    except ValueError:
        scroll = 0
    Feedback.objects.create(
        user=request.user,
        text=text[:3000],
        path=request.POST.get("path", "")[:500],
        viewport=request.POST.get("viewport", "")[:20],
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:300],
        version=settings.KINDLY_VERSION[:40],
        simple=getattr(request.user, "view_mode", "") == "simple",
        snapshot=_snapshot(request.FILES.get("snapshot")) if request.POST.get("with_snapshot") == "yes" else None,
        scroll=scroll,
    )
    return JsonResponse({"ok": True})
