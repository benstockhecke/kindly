"""
The product's name as a setting (MD-04, Zielgruppen Z0.3, ADR-0122).

Texts never contain the name itself but the placeholder ``%(brand)s`` (Python) or ``{{ brand }}`` (templates);
``tests/test_brand.py`` checks the catalogue. The name is put in where every translation passes through:
the translation objects' ``gettext`` and ``ngettext``. That way lazy texts (module level), plural forms,
contexts and template tags all get it, and a text that is formatted afterwards with its own values still works
(the placeholder is gone before). ``%%(brand)s`` (an escaped percent sign) is left alone.
"""

from __future__ import annotations

import re

from django.conf import settings

PLACEHOLDER = re.compile(r"(?<!%)%\(brand\)s")


def name() -> str:
    return settings.KINDLY_BRAND_NAME


def fill(text):
    if isinstance(text, str) and "(brand)s" in text:
        return PLACEHOLDER.sub(lambda _m: name(), text)
    return text


def install() -> None:
    """Once, from CoreConfig.ready()."""
    from django.utils.translation import trans_real

    cls = trans_real.DjangoTranslation
    if getattr(cls, "_kindly_brand", False):
        return
    plain, plural = cls.gettext, cls.ngettext

    def gettext(self, message):
        return fill(plain(self, message))

    def ngettext(self, singular, plural_text, number):
        return fill(plural(self, singular, plural_text, number))

    cls.gettext, cls.ngettext, cls._kindly_brand = gettext, ngettext, True


def context(request) -> dict:
    """``{{ brand }}`` in every template, and whether the crisis hints show (``KINDLY_CRISIS_HINTS``)."""
    return {"brand": name(), "crisis_hints": settings.KINDLY_CRISIS_HINTS}
