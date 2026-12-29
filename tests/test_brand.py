"""
The product's name as a setting (MD-04, Zielgruppen Z0.3, ADR-0122): texts carry a placeholder, the name comes
from KINDLY_BRAND_NAME. Technical names stay (concept codes "kindly:…", domains, settings).
"""

import re
from pathlib import Path

import pytest
from django.test import Client
from django.utils import translation

LOCALE = Path(__file__).resolve().parent.parent / "src" / "locale"
NAME = re.compile(r"\bkindly\b(?!-|_|@|/|\.\w|:\w|:<|')", re.IGNORECASE)


@pytest.mark.parametrize("language", ["de", "de_Formal"])
def test_the_catalogue_names_the_product_only_through_the_placeholder(language):
    po = (LOCALE / language / "LC_MESSAGES" / "django.po").read_text(encoding="utf-8")
    found = []
    for entry in po.split("\n\n"):
        if entry.startswith("#~") or entry.lstrip().startswith(('msgid ""\nmsgstr ""\n"Project', "# ")):
            continue  # obsolete entries and the header
        text = "".join(re.findall(r'^(?:msgid|msgid_plural|msgstr(?:\[\d\])?)? ?"(.*)"$', entry, re.M))
        if NAME.search(text):
            found.append(text[:80])
    assert not found, found[:10]


def test_the_name_comes_from_the_setting(settings):
    settings.KINDLY_BRAND_NAME = "Lumen"
    with translation.override("de"):
        assert translation.gettext("%(brand)s sends it by email") == "Lumen schickt sie per E-Mail"
        assert "Lumen" in str(
            translation.gettext_lazy("How %(brand)s addresses you in every text and email (in German: du or Sie).")
        )
        # a text formatted afterwards with its own values still works
        assert "Lumen" in translation.gettext(
            "%(name)s is in your address book, linked with their %(brand)s account."
        ) % {"name": "Anna"}


@pytest.mark.django_db
def test_pages_show_the_configured_name(settings):
    settings.KINDLY_BRAND_NAME = "Lumen"
    page = Client().get("/accounts/login/").content.decode()
    assert "Lumen" in page and "<title>" in page
    assert not re.search(r">\s*kindly\s*<", page)
