#!/usr/bin/env python3
"""Checks over the whole tree that the test image cannot make, because it holds only parts of docs/:

* links and pictures of the documentation lead somewhere,
* every setting of compose.release.yaml is explained in the reference,
* the introduction says what it must, in both languages (ADR-0193),
* a fresh installation starts safe: operator switches off, no beta, no waiting list, no operator's own details.

    python3 ci/checks.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START_OFF = "assistant_advice,questionnaire_bands,cpap_rating,pressure_threshold"
INTRODUCTIONS = {
    "ueber-kindly.md": (
        "Wie kindly entstanden ist",
        "Für wen",
        "Dienst für mehrere",
        "keine Rechtsberatung",
        "2017/745",
    ),
    "about.md": ("How kindly came about", "Whom kindly is for", "service for several", "not legal advice", "2017/745"),
}


def documentation() -> list[str]:
    docs, wrong = ROOT / "docs", []
    pages = [
        *(docs / name for name in ("README.md", *INTRODUCTIONS)),
        *sorted((docs / "handbuch").glob("*.md")),
        *sorted((docs / "install").glob("*.md")),
        ROOT / "install" / "AGENT.md",
        *(ROOT / name for name in ("README.md", "README.de.md", "CONTRIBUTING.md", "SECURITY.md", "CLAUDE.md")),
    ]
    for page in pages:
        text = page.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text) + re.findall(r'<img src="([^"]+)"', text):
            if not re.match(r"[a-z]+:", target) and not (page.parent / target).exists():
                wrong.append(f"{page.relative_to(ROOT)}: the link {target} leads nowhere")
    reference = (docs / "handbuch" / "referenz.md").read_text(encoding="utf-8")
    for setting in sorted(set(re.findall(r"\$\{(KINDLY_[A-Z_0-9]+)", compose()))):
        if f"`{setting}`" not in reference:
            wrong.append(f"docs/handbuch/referenz.md does not explain {setting}")
    for name, words in INTRODUCTIONS.items():
        text = (docs / name).read_text(encoding="utf-8")
        wrong += [f"docs/{name} does not say: {w}" for w in words if w not in text]
    return wrong


def compose() -> str:
    return (ROOT / "compose.release.yaml").read_text(encoding="utf-8")


def defaults() -> list[str]:
    text, wrong = compose(), []
    wrong += [f"{name} is on in a fresh installation" for name in re.findall(r"\$\{(KINDLY_[A-Z_]+):-true\}", text)]
    if f"${{KINDLY_MEDICAL_START_OFF:-{START_OFF}}}" not in text:
        wrong.append("KINDLY_MEDICAL_START_OFF does not keep the medical parts without a switch off")
    for name in ("KINDLY_OPERATOR_HOSTING", "KINDLY_ISSUE_URL", "KINDLY_OPERATOR_NAME"):
        if f"${{{name}:-}}" not in text:
            wrong.append(f"{name} must be empty: only the operator knows it")
    if "${KINDLY_BIND:-127.0.0.1}" not in (ROOT / "compose.yaml").read_text(encoding="utf-8"):
        wrong.append("the development stack must listen on this machine only")
    return wrong


if __name__ == "__main__":
    found = documentation() + defaults()
    for line in found:
        print("WRONG: " + line)
    print("checks: " + ("FAILED" if found else "ok"))
    sys.exit(1 if found else 0)
