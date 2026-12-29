"""
Numbers as people type them (test of 2026-12-07, I18N-02).

kindly shows numbers with the separators of the language ("10.000" and
"36,5" in German, "10,000" and "36.5" in English), so people type them that
way too. Replacing "," by "." made "10.000" steps the number 10. Here:

* the language's decimal separator is the decimal separator;
* the other one, and spaces, group thousands when they really do (groups of
  three digits);
* a single other separator with fewer or more than three digits behind it is
  read as a decimal point, since people type "36.5" in German too;
* a single other separator with exactly three digits behind it ("1.234" in
  German) can be either: whole numbers (steps) take it as thousands, for
  everything else the number is ambiguous and the caller asks back.
"""

from __future__ import annotations

import re

from django.utils import translation

SPACES = re.compile(r"[\s   ']")


class Ambiguous(ValueError):
    """ "1.234" in German: one thousand or one point two? The person is asked."""


def _decimal_mark(language: str | None) -> str:
    return "," if (language or translation.get_language() or "de").lower().startswith("de") else "."


def _grouped(part: str) -> bool:
    groups = part.split("\x00")
    return bool(re.fullmatch(r"\d{1,3}", groups[0])) and all(re.fullmatch(r"\d{3}", g) for g in groups[1:])


def parse_decimal(text, *, whole: bool = False, language: str | None = None) -> float | None:
    """The number in ``text`` or None when it is none. Raises Ambiguous for "1.234" unless ``whole``."""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    raw = SPACES.sub("", str(text)).replace("−", "-")
    if not raw:
        return None
    sign = "-" if raw.startswith("-") else ""
    raw = raw.lstrip("+-")
    if not re.fullmatch(r"[\d.,]+", raw) or not re.search(r"\d", raw):
        return None
    mark = _decimal_mark(language)
    other = "." if mark == "," else ","
    if mark in raw and other in raw:  # "1.234,5": the last separator is the decimal one
        last = max(raw.rfind(mark), raw.rfind(other))
        decimal_sep = raw[last]
        group_sep = other if decimal_sep == mark else mark
        whole_part, frac = raw[:last], raw[last + 1 :]
        if decimal_sep in whole_part or not _grouped(whole_part.replace(group_sep, "\x00")) or not frac.isdigit():
            return None
        return float(f"{sign}{whole_part.replace(group_sep, '')}.{frac}")
    if raw.count(mark) == 1 and other not in raw:
        whole_part, frac = raw.split(mark)
        return float(f"{sign}{whole_part or '0'}.{frac}") if frac.isdigit() or not frac else None
    if other in raw:
        parts = raw.split(other)
        if len(parts) > 2:  # "1.234.567": only groups
            return float(sign + "".join(parts)) if _grouped(raw.replace(other, "\x00")) else None
        whole_part, frac = parts
        if not frac.isdigit():
            return None
        if len(frac) == 3 and _grouped(raw.replace(other, "\x00")):
            if whole:
                return float(sign + whole_part + frac)
            raise Ambiguous(text)
        return float(f"{sign}{whole_part or '0'}.{frac}")
    if raw.count(mark) > 1:
        return None
    return float(sign + raw)


def parse_or_none(text, **kwargs) -> float | None:
    """For machine input and places that cannot ask: an ambiguous number counts as none."""
    try:
        return parse_decimal(text, **kwargs)
    except Ambiguous:
        return None


def shown(value, decimals: int | None = None) -> str:
    """A number as kindly shows it (design review 2026-12-08, DR-16): the separators of the language,
    thousands grouped, and no ",0" on counts. ``decimals`` comes from the catalogue (steps 0, sleep 1);
    without it a whole number has none and any other at most one."""
    from django.utils.formats import number_format

    if value is None or value == "":
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if decimals is None:
        decimals = 0 if round(number, 1).is_integer() else 1
    number = round(number, decimals)
    if number == 0:
        number = 0.0  # no "-0"
    return number_format(
        int(number) if decimals == 0 else number, decimal_pos=decimals or None, use_l10n=True, force_grouping=True
    )
