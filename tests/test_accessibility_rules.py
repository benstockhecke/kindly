"""
Accessibility rules that hold in the templates (test of 2026-12-07, AP 7). The browser checks run in
ci/a11y/audit.py; these are the quick ones without a browser.
"""

import re
from pathlib import Path

import pytest
from django.test import Client
from django.urls import reverse

from conftest import login

SRC = Path(__file__).resolve().parent.parent / "src"


def test_every_scroll_region_can_be_reached_by_keyboard():
    """B10: a region that scrolls needs tabindex, a role and a name."""
    missing = []
    for path in SRC.rglob("*.html"):
        for tag in re.findall(r'<div class="(?:table-scroll|cal-body)[^"]*"[^>]*>', path.read_text(encoding="utf-8")):
            if 'tabindex="0"' not in tag or "aria-label" not in tag:
                missing.append(f"{path.relative_to(SRC)}: {tag[:60]}")
    assert missing == []


@pytest.mark.django_db
def test_skip_link_menu_name_and_error_pages(make_user):
    """B07, B15, B17."""
    make_user("a11y@example.com")
    c = Client()
    login(c, "a11y@example.com")
    page = c.get(reverse("home")).content.decode()
    assert 'class="skip-link" href="#main"' in page and 'id="main"' in page
    assert "<summary aria-label=" not in page  # the visible name is the accessible name
    missing = c.get("/no-such-page/")
    assert missing.status_code == 404 and "<title>" in missing.content.decode() and 'lang="' in missing.content.decode()
    wrong = c.get(reverse("session_keep_alive"), HTTP_ACCEPT="text/html")
    assert wrong.status_code == 405 and "<title>" in wrong.content.decode()


@pytest.mark.django_db
def test_widgets_can_be_arranged_without_dragging(make_user):
    """B02: every move and size without dragging. The buttons and the live region are the app's now
    (frontend/src/features/home/Arrange.test.tsx); the server hands it the sizes each kind may have and stores a
    single step like any other change."""
    make_user("a11y@example.com")
    c = Client()
    login(c, "a11y@example.com")
    found = c.get("/api/v1/home/start").json()
    assert found["kinds"] and all(k["min"] <= k["max"] for k in found["kinds"])
    places = [{k: w[k] for k in ("id", "x", "y", "w", "h")} for w in found["widgets"]]
    places[0]["y"] += 1
    stored = c.put("/api/v1/home/layout", {"widgets": places}, content_type="application/json")
    assert stored.status_code == 200 and len(stored.json()["widgets"]) == len(places)
