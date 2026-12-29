"""
The architecture decisions (docs/adr/README.md) keep their form: number and title, a status that starts with one of
three words, a date, every ADR in the list, and a reverse link where a newer ADR changes an older one.
"""

import re
from pathlib import Path

ADR = Path(__file__).resolve().parent.parent / "docs" / "adr"
STATUS = re.compile(r"^- Status: \**(Entwurf|Angenommen|Zurückgenommen)", re.M)


def _all():
    return {p.name[:4]: p for p in sorted(ADR.glob("[0-9][0-9][0-9][0-9]-*.md")) if not p.name.startswith("0000")}


def test_every_adr_has_its_number_status_and_date():
    numbers = [p.name[:4] for p in ADR.glob("[0-9][0-9][0-9][0-9]-*.md")]
    assert len(numbers) == len(set(numbers)), "two files share a number"
    for number, path in _all().items():
        text = path.read_text(encoding="utf-8")
        assert text.startswith(f"# ADR-{number}: "), path.name
        assert STATUS.search(text), f"{path.name}: status must start with Entwurf, Angenommen or Zurückgenommen"
        assert re.search(r"^- Datum: \d{4}-\d{2}-\d{2}", text, re.M), path.name


def test_every_adr_is_in_the_list():
    listed = (ADR / "README.md").read_text(encoding="utf-8")
    missing = [p.name for p in _all().values() if f"]({p.name})" not in listed]
    assert not missing, f"add to docs/adr/README.md: {missing}"


def test_a_changed_adr_names_what_changed_it():
    adrs = _all()
    for number, path in adrs.items():
        head = path.read_text(encoding="utf-8").split("\n## ", 1)[0]
        for line in head.splitlines():
            if not re.match(r"^- (Ändert|Ersetzt teilweise)\b", line):
                continue
            for older in re.findall(r"ADR-(\d{4})", line):
                if older in adrs and older != number:
                    target = adrs[older].read_text(encoding="utf-8").split("\n## ", 1)[0]
                    assert f"ADR-{number}" in target, f"ADR-{older} should say: - Geändert durch: ADR-{number}"


def test_links_between_adrs_lead_somewhere():
    broken = [
        f"{path.name} -> {target}"
        for path in ADR.glob("*.md")
        for target in re.findall(r"\]\(([^)#:/]+\.md)", path.read_text(encoding="utf-8"))
        if not (ADR / target).exists()
    ]
    assert not broken, broken
