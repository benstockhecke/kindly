"""
The shell of the app (ADR-0162): Django answers the address of a page that has moved to React with a small page
that loads the app's program; the app then fetches its data from the API. Sign-in, second factor, consent and the
role are checked here as for every page, before anything is sent.

Stage 1 of the move: head and menu still come from ``base.html`` (assistant, feedback, session warning stay as
they are), React fills the content. ``frame`` names the group of pages that share the server-built tabs above the
content: the app changes pages without reloading only within one frame.

* ``shell(frame)``: the view for an address of the app.
* ``assets()``: the entry's script and styles from Vite's manifest (``static/app/.vite/manifest.json``).
* ``service_worker``: ``/sw.js`` from the build, so its scope is the whole site.
* ``offline``: the page the service worker shows without a network; no data of a person.
* ``offline_app``: the shell of the app without a network (ADR-0163): the program only, no data of a person.
"""

from __future__ import annotations

import json
from functools import cache

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

ENTRY = "src/main.tsx"


def _built(name: str):
    from django.contrib.staticfiles import finders

    return finders.find(f"app/{name}")


@cache
def _manifest_at(path: str, changed: float) -> dict:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def assets() -> dict:
    """{"script": ..., "styles": [...], "preload": [...]} as static paths; empty when the app is not built."""
    import os

    path = _built(".vite/manifest.json")
    if not path:
        return {}
    manifest = _manifest_at(path, os.path.getmtime(path))
    entry = manifest.get(ENTRY)
    if not entry:
        return {}
    styles, preload, seen = list(entry.get("css", [])), [], set()

    def walk(key):
        for name in manifest.get(key, {}).get("imports", []):
            if name in seen:
                continue
            seen.add(name)
            chunk = manifest.get(name, {})
            preload.append(chunk.get("file"))
            styles.extend(c for c in chunk.get("css", []) if c not in styles)
            walk(name)

    walk(ENTRY)
    return {
        "script": f"app/{entry['file']}",
        "styles": [f"app/{s}" for s in styles],
        "preload": [f"app/{p}" for p in preload if p],
    }


def boot(request, frame: str) -> dict:
    """What the app needs before its first call: how to address the person, their zone, the CSRF value."""
    from django.conf import settings
    from django.middleware.csrf import get_token
    from django.templatetags.static import static
    from django.utils import timezone, translation

    from .address import FORMAL

    language = translation.get_language() or settings.LANGUAGE_CODE
    user = getattr(request, "user", None)
    return {
        **offline_boot(user),
        "language": language.split("-")[0],
        "formal": language == FORMAL,
        "crisis_hints": settings.KINDLY_CRISIS_HINTS,
        "time_zone": timezone.get_current_timezone_name(),
        "csrf": get_token(request),
        "frame": frame,
        "icons": static("icons/sprite.svg"),
        "brand": getattr(settings, "KINDLY_BRAND_NAME", "kindly"),
        "version": getattr(settings, "KINDLY_VERSION", "dev"),
    }


def offline_boot(user) -> dict:
    """What the app needs for offline use (ADR-0163): whether this account may use it, and a tag of the account
    (not its id) so that a device deletes its offline copy when another account signs in on it."""
    import hashlib
    import hmac

    from django.conf import settings

    may = bool(
        user is not None
        and user.is_authenticated
        and getattr(user, "subject_id", None)
        and not getattr(user, "accompanies", False)
        and not user.is_staff
        and not user.is_superuser
    )
    if not may:
        return {"offline_use": False, "account": ""}
    tag = hmac.new(settings.SECRET_KEY.encode(), f"offline:{user.subject_id}".encode(), hashlib.sha256)
    return {"offline_use": True, "account": tag.hexdigest()[:24]}


def shell(frame: str = "", title="", width: str = "wide", charts: bool = False, value_chart: bool = False):
    """The view of an address of the app. ``frame``: see the module's text. ``title``: until the app sets its own.
    ``width``: the content's width as the site's stylesheet names it ("wide", "full"). ``charts``: the page draws
    charts with the site's chart library (static/js/chartkit.js, boardcharts.js), which the shell then loads with
    its texts; the app calls it (frontend/src/ui/charts.ts) until the analysis pages move and it is ported.
    ``value_chart``: also the large chart of one value with its axis settings (static/js/values.js)."""

    @login_required
    @never_cache
    @require_GET
    def view(request, *args, **kwargs):
        found = assets()
        if not found:
            raise Http404("the app is not built")
        return render(
            request,
            "app/shell.html",
            {
                "app": found,
                "boot": boot(request, frame),
                "app_title": title,
                "main_class": f"content--{width}",
                "charts": charts,
                "value_chart": value_chart,
            },
        )

    setattr(view, "spa_frame", frame)  # noqa: B010 - for the list of the app's addresses (routes())
    return view


def offline_files() -> list[str]:
    """The site's own files the offline shell needs besides the app (ADR-0163): stylesheet, fonts, icons and the
    chart library. Their addresses carry the release; the service worker keeps them in the device."""
    from django.templatetags.static import static

    names = [
        "css/kindly.css",
        "fonts/AtkinsonHyperlegibleNext-Regular.woff2",
        "fonts/AtkinsonHyperlegibleNext-SemiBold.woff2",
        "icons/sprite.svg",
        "brand/favicon.svg",
        "js/chartkit.js",
        "js/boardcharts.js",
        "js/values.js",
    ]
    found = [static(name) for name in names]
    # the stylesheet asks for its fonts without the release: those addresses as well
    found += [f"/static/{name}" for name in names if name.startswith("fonts/")]
    return found


@require_GET
def service_worker(request):
    from django.conf import settings

    path = _built("sw.js")
    if not path:
        raise Http404
    with open(path, encoding="utf-8") as handle:
        source = handle.read()
    # a new release is a new service worker: it keeps the new stylesheet and the new offline shell
    source = source.replace("__RELEASE__", str(getattr(settings, "KINDLY_VERSION", "dev"))).replace(
        "__STATIC__", json.dumps(offline_files())
    )
    response = HttpResponse(source, content_type="text/javascript; charset=utf-8")
    response["Cache-Control"] = "no-cache"  # the browser asks each time whether there is a new one
    return response


@require_GET
def offline(request):
    return render(request, "app/offline.html")


@require_GET
def offline_app(request):
    """The shell of the app without a network (ADR-0163): the same program, but no data of a person and no
    server-built head; the service worker keeps it and shows it for any page while there is no network. The app
    then asks for the passkey and reads its encrypted copy."""
    found = assets()
    if not found:
        raise Http404("the app is not built")
    from django.conf import settings
    from django.templatetags.static import static
    from django.utils import translation

    from .address import FORMAL

    language = translation.get_language() or settings.LANGUAGE_CODE
    boot = {
        "language": language.split("-")[0],
        "formal": language == FORMAL,
        "crisis_hints": settings.KINDLY_CRISIS_HINTS,
        "time_zone": "",  # the device's own; the zone of the person comes with the stored copy
        "csrf": "",
        "frame": "offline",
        "icons": static("icons/sprite.svg"),
        "brand": getattr(settings, "KINDLY_BRAND_NAME", "kindly"),
        "version": getattr(settings, "KINDLY_VERSION", "dev"),
        "offline": True,
        "offline_use": True,
        "account": "",
    }
    from django.template.loader import render_to_string

    # rendered without the request on purpose: no template tag can then put in something of the person (the axes
    # of their charts, a CSRF value)
    response = HttpResponse(render_to_string("app/offline_app.html", {"app": found, "boot": boot}))
    response["Cache-Control"] = "no-store"  # kept by the service worker only, never by the browser's cache
    return response


def routes() -> list[dict]:
    """Every address the app answers, from the URL configuration: [{"path": "/values/nights/$day/", "frame": ...}].
    Written to ``shared/routes.json`` and compared by tests on both sides, so the server and the app never
    disagree about which pages have moved."""
    import re

    from django.urls import get_resolver

    found: list[dict] = []

    def walk(patterns, prefix):
        for pattern in patterns:
            route = prefix + str(pattern.pattern)
            if hasattr(pattern, "url_patterns"):
                walk(pattern.url_patterns, route)
            elif hasattr(pattern.callback, "spa_frame"):
                # a view answering several fixed addresses (one per topic) names them as one address of the app
                path = getattr(pattern.callback, "spa_route", None) or "/" + re.sub(
                    r"<(?:[a-z]+:)?([a-z_]+)>", lambda found: "$" + found.group(1), route
                )
                if all(known["path"] != path for known in found):
                    found.append({"path": path, "frame": pattern.callback.spa_frame})

    walk(get_resolver().url_patterns, "")
    return sorted(found, key=lambda r: r["path"])
