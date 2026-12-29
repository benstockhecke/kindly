"""
The maintenance mode (ADR-0146): while it is on, Caddy answers every request with the maintenance page (503),
except for browsers that carry the access cookie. request, 2026-12-10: it has to stay independent, so that the core
product can be updated without the notice disappearing.

So the mode does not live in the application, but in a few files on a volume of its own (``maintenance``),
which Caddy reads on every request and no release changes:

* ``on``        present: the mode is on (Caddy's file matcher);
* ``page.html`` the page Caddy shows, written in full when switching on (no stylesheet, no image of the release);
* ``bypass``    the access token, for the administration; ``pass/<token>.token`` is what Caddy looks for: a
  browser with the cookie ``kindly_maintenance`` holding it gets through, and ``/maintenance/pass/<token>/`` sets
  that cookie (handled by Caddy itself, so it works while web is down). Caddy only asks whether the file exists,
  never reads one, so an empty folder (mode off) causes no errors;
* ``state.json`` what the administration shows: since when, by whom, the text, the expected end.

The web process writes them (the administration, ``manage.py maintenance``); Caddy only reads.
Rebuilding or updating web, worker or Caddy keeps the volume and so the mode.
"""

from __future__ import annotations

import json
import os
import secrets
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone, translation

COOKIE = "kindly_maintenance"
PASS_PREFIX = "/maintenance/pass/"


def folder() -> Path:
    return Path(settings.KINDLY_MAINTENANCE_DIR)


def _write(name: str, content: str) -> None:
    """Whole or not at all: Caddy never reads half a file."""
    target = folder() / name
    tmp = target.with_name(f".{target.name}.tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, target)


def is_on() -> bool:
    try:
        return (folder() / "on").exists()
    except OSError:
        return False


def status() -> dict | None:
    """None when off; else since, by, message, until (datetime or None) and the access token."""
    if not is_on():
        return None
    try:
        data = json.loads((folder() / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    for key in ("since", "until"):
        data[key] = datetime.fromisoformat(data[key]) if data.get(key) else None
    data["token"] = token()
    return data


def token() -> str:
    try:
        return (folder() / "bypass").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def pass_path(value: str | None = None) -> str:
    return f"{PASS_PREFIX}{value or token()}/"


def page(message: str = "", until: datetime | None = None) -> str:
    with translation.override(settings.LANGUAGE_CODE):
        return render_to_string(
            "notices/maintenance_page.html",
            {
                "message": message,
                "until": timezone.localtime(until) if until else None,
                "brand": getattr(settings, "KINDLY_BRAND_NAME", "kindly"),
            },
        )


def switch_on(message: str = "", until: datetime | None = None, by: str = "") -> str:
    """On (or, when on, a new text): returns the access token, which stays while the mode stays on."""
    folder().mkdir(parents=True, exist_ok=True)
    value = token() if is_on() and token() else secrets.token_urlsafe(24)
    since = (status() or {}).get("since") or timezone.now()
    _write("page.html", page(message, until))
    (folder() / "pass").mkdir(exist_ok=True)
    _write(f"pass/{value}.token", "")
    _write("bypass", value)
    _write(
        "state.json",
        json.dumps(
            {"since": since.isoformat(), "by": by, "message": message, "until": until.isoformat() if until else None}
        ),
    )
    _write("on", "")  # last: Caddy switches with this file, when page and token are there
    return value


def switch_off() -> None:
    """Off; the token goes too, so that an old link gives no access during the next maintenance."""
    for name in ("on", "bypass", "state.json"):
        try:
            (folder() / name).unlink()
        except FileNotFoundError:
            pass
    for old in (folder() / "pass").glob("*.token") if (folder() / "pass").is_dir() else ():
        old.unlink(missing_ok=True)
