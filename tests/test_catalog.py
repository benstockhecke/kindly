"""
The translation catalog stays a catalog (test of 2026-12-07, I18N-01): no
build log in front of it, nothing fuzzy, nothing untranslated. Fast, no database.
"""

import re
from pathlib import Path

PO = Path(__file__).resolve().parent.parent / "src" / "locale" / "de" / "LC_MESSAGES" / "django.po"


def _entries(text):
    return [block for block in text.split("\n\n") if "msgid" in block]


def test_the_catalog_starts_with_its_header_and_has_no_build_log():
    text = PO.read_text(encoding="utf-8")
    assert text.startswith("# German translations for kindly.")
    assert not re.search(r"^#\s?\d+ (\[|DONE|CACHED|naming|exporting|resolve|transferring)", text, re.M)


def test_every_entry_is_translated_and_none_is_fuzzy():
    untranslated, fuzzy = [], []
    for block in _entries(PO.read_text(encoding="utf-8"))[1:]:  # the first one is the header
        if not re.search(r"^msgid ", block, re.M):
            continue  # obsolete entries (#~) are kept for reference only
        if re.search(r"^#,.*\bfuzzy\b", block, re.M):
            fuzzy.append(block)
        strings = re.findall(r'^msgstr(?:\[\d\])? ((?:".*"\n?)+)', block + "\n", re.M)
        if not strings or any(re.sub(r'"\s*"', "", s).strip() == '""' for s in strings):
            untranslated.append(block.splitlines()[-1][:80])
    assert not fuzzy and not untranslated, (fuzzy[:3], untranslated[:3])
