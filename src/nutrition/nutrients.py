"""The nutrients kindly knows (ADR-0089): the 138 components of BLS 4.0 plus
three only Ciqual has, with German and English names, unit and group."""

from __future__ import annotations

import gzip
import json
from functools import cache
from pathlib import Path

from django.utils.translation import get_language

DATA = Path(__file__).resolve().parent / "data"
# Groups (BLS names) in the order shown; the first three open (usability: vitamins and minerals first).
GROUP_ORDER = (
    "Wasserlösliche Vitamine",
    "Fettlösliche Vitamine",
    "Elemente",
    "Fettsäuren",
    "Ballaststoffe",
    "Kohlenhydrate (ohne Ballaststoffe)",
    "Zuckeralkohole",
    "Aminosäuren",
    "Organische Säuren",
    "Sonstige Nährstoffe",
    "Makronährstoffe",
)
OPEN = 3
# Plainer names for groups whose BLS name says little to most people.
GROUP_LABEL = {"Elemente": ("Mineralstoffe und Spurenelemente", "Minerals and trace elements")}
# Not shown: water and ash say nothing about nourishment.
HIDDEN = {"WATER", "ASH"}
# Already in the diary's own values: not estimated again (the app's numbers come first).
FROM_DIARY = {"ENERCJ", "ENERCC", "FAT", "CHO", "PROT625", "SUGAR", "FIBT", "ALC", "NACL"}


@cache
def catalog() -> dict:
    with gzip.open(DATA / "nutrients.json.gz", "rt", encoding="utf-8") as f:
        return json.load(f)


def name(key: str) -> str:
    entry = catalog().get(key) or {}
    return entry.get("de" if (get_language() or "de").startswith("de") else "en") or key


def group(key: str) -> str:
    entry = catalog().get(key) or {}
    german = (get_language() or "de").startswith("de")
    label = GROUP_LABEL.get(entry.get("group_de", ""))
    if label:
        return label[0 if german else 1]
    return entry.get("group_de" if german else "group_en") or ""


def unit(key: str) -> str:
    return (catalog().get(key) or {}).get("unit", "")
