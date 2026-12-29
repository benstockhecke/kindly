"""Numbers as people type them (test of 2026-12-07, I18N-02). No database."""

import re
from pathlib import Path

import pytest

from core.numbers import Ambiguous, parse_decimal, parse_or_none


@pytest.mark.parametrize(
    "text,language,whole,expected",
    [
        ("10.000", "de", True, 10000),
        ("1.234,5", "de", False, 1234.5),
        ("36,45", "de", False, 36.45),
        ("36.5", "de", False, 36.5),
        ("82,5", "de", False, 82.5),
        ("10 000", "de", True, 10000),
        ("1.234.567", "de", True, 1234567),
        ("-3,2", "de", False, -3.2),
        ("7", "de", False, 7),
        ("10,000", "en", True, 10000),
        ("36.45", "en", False, 36.45),
        ("1,234.5", "en", False, 1234.5),
        ("36,5", "en", False, 36.5),
    ],
)
def test_numbers_as_typed(text, language, whole, expected):
    assert parse_decimal(text, language=language, whole=whole) == expected


@pytest.mark.parametrize("text,language", [("1.234", "de"), ("10.000", "de"), ("1,234", "en")])
def test_a_single_group_of_three_is_asked_back_for_measured_values(text, language):
    with pytest.raises(Ambiguous):
        parse_decimal(text, language=language)
    assert parse_or_none(text, language=language) is None


@pytest.mark.parametrize("text", ["", "abc", "1,2,3", "1.2.3,4.5", "12a", ",", "1..2"])
def test_what_is_no_number(text):
    assert parse_or_none(text, language="de") is None


def test_no_new_comma_replacing_outside_the_parser():
    src = Path(__file__).resolve().parent.parent / "src"
    found = [
        str(p.relative_to(src))
        for p in src.rglob("*.py")
        if re.search(r"""replace\(\s*["'],["']\s*,\s*["']\.["']\s*\)""", p.read_text(encoding="utf-8"))
    ]
    assert found == [], "use core.numbers.parse_decimal"
