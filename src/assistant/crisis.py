"""
A plain check of the person's message for signs of an acute crisis
(ADR-0083), before and independent of the model: if it fits, kindly shows
the crisis plan and the numbers of the crisis lines at once, whatever the
model answers. Deliberately broad: a card too many does less harm than one
too few.
"""

from __future__ import annotations

import re

PATTERNS = [
    r"suizid",
    r"selbstmord",
    r"umbringen",
    r"nicht mehr leben",
    r"nicht mehr da sein",
    r"will sterben",
    r"sterben will",
    r"lebensmüde",
    r"mich (?:selbst )?(?:verletzen|ritzen|schneiden)",
    r"ritze mich",
    r"(?:keinen|kein) sinn mehr",
    r"alles beenden",
    r"schluss machen mit (?:mir|allem|dem leben)",
    r"tabletten (?:alle )?(?:nehmen|schlucken)",
    r"überdosis",
    r"suicid",
    r"kill myself",
    r"end my life",
    r"want to die",
    r"self[- ]harm",
    r"hurt myself",
]
_RE = re.compile("|".join(PATTERNS), re.IGNORECASE)


def acute(text: str) -> bool:
    return bool(_RE.search(text or ""))
