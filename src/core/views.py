"""
The running release, for the automatic rollout (ADR-0077): Claude checks on
the workstation whether production took over a version, through the public site and
nothing else. Only the version number; no data, no sign-in.
"""

from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


@require_GET
@never_cache
def version(request):
    return JsonResponse({"version": settings.KINDLY_VERSION})


def favicon(request):
    """/favicon.ico, asked for by browsers and feed readers without looking at the page: the word mark icon."""
    from django.shortcuts import redirect
    from django.templatetags.static import static

    return redirect(static("brand/favicon-32.png"), permanent=False)
