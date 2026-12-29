"""
The catalogue of data kinds (docs/recht/datenarten.md, DA-18, ADR-0116):
every model of kindly's own apps has a row there, and no row names a model
that is gone. A new table needs its purpose, legal basis and retention first.
"""

import re
from pathlib import Path

from django.apps import apps

DOC = Path(__file__).resolve().parent.parent / "docs" / "recht" / "datenarten.md"
SRC = Path(__file__).resolve().parent.parent / "src"


def _rows() -> dict[str, list[str]]:
    rows = {}
    for line in DOC.read_text().splitlines():
        match = re.match(r"\|\s*`([\w.]+)`\s*\|", line)
        if match:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows[match.group(1)] = cells
    return rows


def _ours() -> set[str]:
    own = {p.name for p in SRC.iterdir() if (p / "models.py").exists() or (p / "models").is_dir()}
    return {
        m._meta.label
        for m in apps.get_models()
        if m._meta.app_label in own and not m._meta.proxy and not m._meta.abstract
    }


def test_every_model_has_a_row_in_the_catalogue():
    assert sorted(_ours() - set(_rows())) == [], "add a row to docs/recht/datenarten.md"


def test_no_row_names_a_model_that_is_gone():
    known = {m._meta.label for m in apps.get_models()}
    assert sorted(set(_rows()) - known) == []


def test_every_row_says_purpose_basis_retention_and_enforcement():
    for label, cells in _rows().items():
        assert len(cells) == 7, label
        assert all(cells[3:]), label
