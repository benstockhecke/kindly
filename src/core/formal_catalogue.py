"""
Builds the formal German catalogue (ADR-0111): src/locale/de_Formal/LC_MESSAGES/django.po from the German one.

The Sie version is a complete second catalogue with the same messages. For every message of the German
catalogue it keeps the formal translation already there; a new message whose German text does not address the
reader is copied; a new message that does (du, dich, dein …, or a verb at the start such as "Wähle") is left
empty and listed, to be translated by hand. tests/test_address.py fails while one is empty.

    python3 src/core/formal_catalogue.py [--apply formal.json]   (tooling, not imported by the app)

``formal.json`` (optional): {"msgid" or "msgctxt\\x04msgid": "formal text" or [forms]} to fill in.
"""

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GERMAN = ROOT / "src/locale/de/LC_MESSAGES/django.po"
FORMAL = ROOT / "src/locale/de_Formal/LC_MESSAGES/django.po"
ADDRESS = re.compile(r"\b([Dd]u|[Dd]ich|[Dd]ir|[Dd]ein(?:e|en|em|er|es)?)\b")
# a sentence starting with an informal imperative ("Wähle", "Gib", "Melde"): not certain, so never copied
IMPERATIVE = re.compile(
    r"(?:^|[.!?]\s+)(?:[A-ZÄÖÜ][a-zäöüß]+e|Gib|Nimm|Lies|Sieh|Hilf|Iss|Vergiss|Schau|Sag|Hol|Such|Trag|"
    r"Mach|Leg|Stell|Schick|Lass|Bleib|Komm|Geh|Tipp|Zieh)\s(?!\w+\s(?:ist|sind|wird|werden)\b)"
)


def _unquote(lines):
    return "".join(ast.literal_eval(line) for line in lines)


def quote(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'


def parse(text: str) -> list[dict]:
    """Entries as {"comments": [...], "fields": {name: [quoted lines]}, "order": [...]}, the header first."""
    entries = []
    for block in text.strip("\n").split("\n\n"):
        entry = {"comments": [], "fields": {}, "order": []}
        key = None
        for line in block.split("\n"):
            if line.startswith("#"):
                entry["comments"].append(line)
                continue
            match = re.match(r'^(msgctxt|msgid_plural|msgid|msgstr(?:\[\d\])?) (".*")$', line)
            if match:
                key = match.group(1)
                entry["fields"][key] = [match.group(2)]
                entry["order"].append(key)
            elif line.startswith('"') and key:
                entry["fields"][key].append(line)
        entries.append(entry)
    return entries


def value(entry, key):
    return _unquote(entry["fields"][key]) if key in entry["fields"] else None


def key_of(entry) -> str:
    ctx = value(entry, "msgctxt")
    return (ctx + "\x04" if ctx is not None else "") + (value(entry, "msgid") or "")


def strings(entry) -> list[str]:
    return [value(entry, k) for k in entry["order"] if k.startswith("msgstr")]


def obsolete(entry) -> bool:
    return any(c.startswith("#~") for c in entry["comments"])


def addresses(text: str) -> bool:
    return bool(ADDRESS.search(text) or IMPERATIVE.search(text))


def dump(entries) -> str:
    out = []
    for entry in entries:
        lines = list(entry["comments"])
        for k in entry["order"]:
            first, *rest = entry["fields"][k]
            lines.append(f"{k} {first}")
            lines += rest
        out.append("\n".join(lines))
    return "\n\n".join(out) + "\n"


def main(argv):
    fill = {}
    if "--apply" in argv:
        fill = json.loads(Path(argv[argv.index("--apply") + 1]).read_text(encoding="utf-8"))
    german = [e for e in parse(GERMAN.read_text(encoding="utf-8")) if not obsolete(e)]
    known = {}
    if FORMAL.exists():
        for e in parse(FORMAL.read_text(encoding="utf-8"))[1:]:
            if not obsolete(e) and all(strings(e)):
                known[key_of(e)] = strings(e)
    header = german[0]
    header = {
        "comments": ["# German translations for kindly, formal address (Sie, ADR-0111).", "#"],
        "fields": dict(header["fields"]),
        "order": list(header["order"]),
    }
    header["fields"]["msgstr"] = [
        line.replace("Language: de\\n", "Language: de_Formal\\n") for line in header["fields"]["msgstr"]
    ]
    out, missing, copied = [header], [], 0
    for e in german[1:]:
        key = key_of(e)
        new = {
            "comments": [
                c for c in e["comments"] if c.startswith("#:") or c.startswith("#.") or c == "#, python-format"
            ],
            "fields": {k: list(v) for k, v in e["fields"].items()},
            "order": list(e["order"]),
        }
        names = [k for k in e["order"] if k.startswith("msgstr")]
        forms = fill.get(key, known.get(key))
        if forms is None and all(strings(e)) and not any(addresses(s) for s in strings(e)):
            forms, copied = strings(e), copied + 1
        if forms is None:
            missing.append(value(e, "msgid"))
            forms = [""] * len(names)
        if isinstance(forms, str):
            forms = [forms]
        for name, text in zip(names, forms):
            new["fields"][name] = [quote(text)]
        out.append(new)
    FORMAL.parent.mkdir(parents=True, exist_ok=True)
    FORMAL.write_text(dump(out), encoding="utf-8")
    print(f"{len(out) - 1} messages, {copied} copied without an address, {len(missing)} to translate")
    for text in missing:
        print("  -", text)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
