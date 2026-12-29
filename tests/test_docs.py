"""
The handbook (docs/handbuch, docs/ueber-kindly.md; ADR-0193) follows the code: every building block, every
medical function is in it. The image holds only docs/handbuch; the links, the operator settings and the
introduction are checked where the whole tree is (publish/selftest.py).
"""

from pathlib import Path

from django.utils import translation

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def test_every_building_block_is_in_the_reference():
    from core.modules import MODULES

    reference = (DOCS / "handbuch" / "referenz.md").read_text(encoding="utf-8")
    with translation.override("de"):
        missing = [str(m.name) for m in MODULES.values() if m.source == "code" and f"**{m.name}**" not in reference]
    assert missing == [], "add them to docs/handbuch/referenz.md"


def test_every_medical_function_is_explained():
    from core import medical

    chapter = (DOCS / "handbuch" / "07-medizinische-funktionen.md").read_text(encoding="utf-8")
    with translation.override("de"):
        missing = [
            str(p.name)
            for key, p in medical.PARTS.items()
            if f"**{p.name}**" not in chapter or (p.setting and f"`{p.setting}`" not in chapter)
        ]
    assert missing == [], "add them to docs/handbuch/07-medizinische-funktionen.md"
