"""
Design review of 2026-12-08 (ADR-0110): print, mails, numbers, reference ranges, no counting messages, calm
sliders. The browser measurements (first screen, layout shift, print pages) run in ci/design. Synthetic only.
"""

import re
from pathlib import Path

import pytest
from django.core import mail
from django.test import Client
from django.urls import reverse
from django.utils import timezone, translation

from conftest import report_page
from core.rls import subject_context
from test_sharing import signed_in

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    user = make_user("alice@example.com")
    user.official_name, user.birth_year = "Alice Example", 1980
    user.save()
    return user


def test_counts_have_no_point_zero_and_group_thousands():
    """DR-16: "5107,0" on the report for the doctor."""
    from core.numbers import shown

    with translation.override("de"):
        assert shown(5107.0) == "5.107" and shown(212.0) == "212" and shown(8000, 0) == "8.000"
        assert shown(7.3, 1) == "7,3" and shown(-0.2, 0) == "0"
    with translation.override("en"):
        assert shown(5107.0) == "5,107"


def test_the_report_marks_lab_values_outside_the_range_and_has_a_head_for_every_page(alice):
    """DR-12, DR-16, DR-25."""
    client = signed_in("alice@example.com")
    day = timezone.localdate().isoformat()
    client.post(
        reverse("health:lab_new"),
        {"concept": "loinc:2093-3", "value": "212", "unit": "mg/dL", "sampled_on": day, "reference_high": "200"},
    )
    client.post(reverse("health:own"), {"area": "activity", "loinc:41950-7": "5107", "day": day})
    with translation.override("de"):
        page = report_page(client, HTTP_ACCEPT_LANGUAGE="de")
    assert "über dem Bereich" in page and "&lt; 200" in page
    assert "212,0" not in page and "5107,0" not in page
    head = re.search(r'<td class="print-running">(.*?)</td>', page, re.S)
    assert head and "Alice Example" in head.group(1) and "kindly" in head.group(1)
    assert "beta-banner" not in page


def test_the_professional_lab_table_has_the_range_and_the_mark(alice):
    from health.labtable import table

    client = signed_in("alice@example.com")
    client.post(
        reverse("health:lab_new"),
        {
            "concept": "loinc:718-7",
            "value": "11,8",
            "unit": "g/dL",
            "sampled_on": timezone.localdate().isoformat(),
            "reference_low": "12",
            "reference_high": "16",
        },
    )
    with subject_context(alice.subject_id):
        found = table(alice.subject_id, 6)
    row = found["rows"][0]
    assert row["cells"][0]["flag"] == "low" and row["reference"]
    template = (SRC / "sharing/templates/sharing/sections/lab.html").read_text()  # a section of its own (ADR-0157)
    assert 'include "health/_lab_table.html" with lab=shown.lab' in template


def test_print_hides_badges_menus_assistant_and_back_links():
    css = (SRC / "static/css/kindly.css").read_text()
    block = re.search(r"@media print \{\n  \.site-header.*?\}", css, re.S).group(0)
    for selector in (".tabbar", ".back-link", "#kindly-assistant", ".no-print", ".site-footer"):
        assert selector in block
    assert "counter(pages)" in css and "85.6mm" in css


def test_the_password_mail_says_kindly_not_the_host(alice):
    """DR-26: "Hallo von 192.168.0.23!"."""
    Client().post(reverse("account_reset_password"), {"email": "alice@example.com"})
    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    text = "\n".join(line for line in message.body.splitlines() if "://" not in line)  # the link itself has the host
    assert "testserver" not in text and "testserver" not in message.subject
    assert "kindly" in message.body and "kindly" in message.subject
    assert "no health data" in message.body or "keine Gesundheitsdaten" in message.body


def test_an_unknown_page_is_kindly_s_own():
    """DR-4: with DEBUG off (as in these tests) the page has kindly's layout."""
    page = Client().get("/gibt-es-nicht/")
    assert page.status_code == 404 and 'class="site-header' in page.content.decode()


FORBIDDEN = (r"Tage mit Einträgen", r"an %\(n\)s Tag", r"des Wegs", r"\bSerien?\b", r"(?i)\bstreaks?\b")


def test_no_counting_messages_in_the_interface():
    """Decision 5.4: no sentences that count days, entries or a share of the way, no streaks ("Seriennummer" and
    "time series" are no streaks)."""
    po = (SRC / "locale/de/LC_MESSAGES/django.po").read_text(encoding="utf-8")
    live = "\n".join(line for line in po.splitlines() if not line.startswith("#"))
    found = [w for w in FORBIDDEN if re.search(w, live)]
    assert found == []


def test_sliders_have_no_traffic_light():
    """Decision 5.4 and D-01: one colour for every step."""
    css = (SRC / "static/css/kindly.css").read_text()
    rules = re.findall(r"([^{}]*\.scale[^{}]*)\{([^}]*)\}", css)
    assert rules
    for selector, body in rules:
        assert "level" not in selector + body, selector
        assert not re.search(r"#(?:c0392b|b23224|22704a|8a5f00)|\bred\b|\bgreen\b", body), selector


def test_an_unset_slider_shows_an_empty_handle_and_says_so():
    """DR-19: "not given" looked like the value 50; request, 2026-12-12: the handle must be visible before the first touch.
    Untouched, it is empty and grey, and the words say that nothing is chosen."""
    css = (SRC / "static/css/kindly.css").read_text()
    assert (
        ".scale-input.is-unset::-webkit-slider-thumb { background: var(--surface); box-shadow: 0 0 0 2px var(--muted); }"
        in css
    )
    template = (SRC / "mind/templates/mind/_scale.html").read_text()
    assert "nothing chosen yet" in template


def test_word_mark_icons_manifest_and_own_font():
    """Decision 5.1 and DR-01: favicon (SVG and PNG), touch icon and manifest; the font served by kindly with its licence."""
    page = Client().get(reverse("account_login")).content.decode()
    for needle in (
        'rel="icon" href="/static/',
        'type="image/svg+xml"',
        'rel="apple-touch-icon"',
        'rel="manifest"',
        "AtkinsonHyperlegibleNext-Regular.woff2",
    ):
        assert needle in page, needle
    assert "fonts.googleapis" not in page and "fonts.gstatic" not in page
    assert (SRC / "static/fonts/OFL.txt").read_text().count("SIL OPEN FONT LICENSE Version 1.1") == 1
    css = (SRC / "static/css/kindly.css").read_text()
    assert 'font-family: "Atkinson Hyperlegible Next", system-ui' in css and "font-display: swap" in css
    assert Client().get("/favicon.ico").status_code == 302


def test_no_filled_red_buttons_outside_dialogs():
    """DR-11: "Delete" in a row is a text in the error colour; the filled red is kept for confirming."""
    found = []
    for path in SRC.rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        outside = re.sub(r"<dialog.*?</dialog>", "", text, flags=re.S)
        for tag in re.findall(r"<button[^>]*class=\"([^\"]*)\"", outside):
            classes = tag.split()
            if "danger" in classes and "link-button" not in classes:
                found.append(f"{path.relative_to(SRC)}: {tag}")
    assert found == []


def test_one_name_for_the_psyche_pages_and_no_code_as_text():
    """DR-09: no extra "Psyche" heading; the catalogue code only as a tooltip."""
    # skills, breathing and activities are the app's now (ADR-0162): the same rule for its pages
    app = SRC.parent / "frontend" / "src" / "features"
    for page in (*app.glob("mindtools/*.tsx"), *app.glob("diary/*.tsx"), *app.glob("stress/*.tsx")):
        assert "psyche-title" not in page.read_text(), page.name
    # the page of one value is the app's now: frontend/src/features/values/ValuePage.test.tsx holds this rule


# The kinds of buttons (DR-20, D-03): a new look for a button is a decision, not a class added in passing.
BUTTON_CLASSES = {
    "button-small",
    "button-secondary",
    "link-button",
    "danger",  # the four kinds and the small size
    "icon-button",
    "chip",
    "chip-toggle",
    "tab",
    "tab--add",
    "menu-action",
    "catalog-item",  # components, not buttons
    "scale-reset",
    "report-print",
    "news-note-close",
    "info-button",
    "assistant-send",
    "assistant-close",  # placement only
    "report-button",
    "head-assistant",
    "head-assistant--row",  # placement only: "Assistant" in the head (ADR-0186)
    "assistant-button",
    "is-on",
    "is-off",  # the assistant's launcher and states
    "button-consequential",  # the administration's actions that work on many (ADR-0152, E5)
}


def test_buttons_use_the_four_kinds():
    found = {}
    for path in SRC.rglob("*.html"):
        for classes in re.findall(r'<button[^>]*class="([^"]*)"', path.read_text(encoding="utf-8")):
            plain = re.sub(r"\{[%{].*?[%}]\}", " ", classes)
            for name in plain.split():
                if name not in BUTTON_CLASSES:
                    found.setdefault(name, str(path.relative_to(SRC)))
    assert found == {}


def test_grid_tracks_never_wider_than_their_box():
    """DR-18: a fixed minimum like minmax(16rem, 1fr) runs out of the screen with large text."""
    css = (SRC / "static/css/kindly.css").read_text()
    assert re.findall(r"minmax\(\d+(?:\.\d+)?rem, 1fr\)", css) == []


def test_reading_text_and_the_scale_of_headings():
    """DR-17, D-04: reading text 17 px, headings 28/21/18 px, methods folded instead of small print."""
    css = (SRC / "static/css/kindly.css").read_text()
    assert ".content { font-size: 1.0625rem; line-height: 1.6; }" in css
    assert "h1 { font-size: 1.75rem;" in css and "h2 { font-size: 1.3rem;" in css and "h3 { font-size: 1.125rem;" in css
    # the method of an analysis, folded: the app's page now (frontend/src/features/analysis/Pages.test.tsx)


def test_an_empty_page_shows_an_example_and_a_topic_its_last_weeks(alice):
    """DR-21 and DR-14."""
    from datetime import timedelta

    from modules.themes import how_you_are

    client = signed_in("alice@example.com")
    empty = client.get("/api/v1/health/values").json()
    assert empty["key"] == [] and empty["areas"] == []  # the app then shows the example, marked as one
    from datetime import datetime
    from types import SimpleNamespace

    from health import own

    today = timezone.localdate()
    with subject_context(alice.subject_id):
        for i in range(0, 50, 3):
            moment = datetime.combine(today - timedelta(days=i), datetime.min.time().replace(hour=8))
            own.save(SimpleNamespace(user=alice), "sleep", {"loinc:93832-4": 6.5 + i % 4 / 4}, moment, warn=False)
        row = how_you_are(alice.subject_id, ["loinc:93832-4"], today)[0]
    assert row["spark"]["line"] and len(row["spark"]["dots"]) >= 5


def test_no_template_comment_runs_over_lines():
    """{# ... #} is one line only in Django; over two lines it is shown as text."""
    found = [
        str(p.relative_to(SRC))
        for p in SRC.rglob("*.html")
        if re.search(r"\{#(?:(?!#\}).)*\n", p.read_text(encoding="utf-8"))
    ]
    assert found == []
