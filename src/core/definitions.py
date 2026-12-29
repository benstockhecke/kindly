"""
Building blocks and themes defined by a file instead of code (ADR-0143).

A definition is a JSON file in ``src/definitions/``, written in this project (not in the administration) and
shipped with a release. It names what the block is and what it brings, in the terms of the contract
(docs/bausteine.md); the apps that own the interfaces turn it into their parts:

* ``"type": "diary"``: an entry block: its own questions in the diary (mind), each rating a value in the
  catalogue (health), shared in its area, exported and deleted like every diary entry.
* ``"type": "theme"``: a theme (package) made of building blocks that exist, with a topic page.

Every text comes in the three forms kindly speaks: ``{"de": …, "de-formal": …, "en": …}``. A file that breaks
a rule stops the start with the file and the rule named; nothing half-loaded goes live.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

FORMAT = 1
FOLDER = Path(__file__).resolve().parent.parent / "definitions"
LANGUAGES = ("de", "de-formal", "en")
KEY = re.compile(r"^[a-z][a-z0-9_]{1,30}$")
KINDS = ("scale", "level", "yesno")  # mind.topics: SCALE, LEVEL, YESNO (free text stays the diary's own note)
DATA_AREAS = ("mind", "body")  # the area its entries are shared in
WHEN = ("moment", "day")
ICON = re.compile(r"^[a-z0-9-]{2,40}$")


class DefinitionError(ValueError):
    pass


from django.utils.functional import Promise  # noqa: E402 - Django's JSON encoder and forms treat it like a lazy text


class Text(Promise):
    """A text of a definition in the language of the request: like ``gettext_lazy``, but from the file."""

    def __init__(self, forms: dict):
        self.forms = dict(forms)

    def __str__(self) -> str:
        from django.utils.translation import get_language

        language = get_language() or "de"
        if language in self.forms:
            return self.forms[language]
        return self.forms["de"] if language.startswith("de") else self.forms["en"]

    def __mod__(self, other):
        return str(self) % other

    def __eq__(self, other):
        return str(self) == str(other)

    def __hash__(self):
        return hash(self.forms["en"])

    def __len__(self):
        return len(str(self))

    def __repr__(self) -> str:
        return f"Text({self.forms['en']!r})"


@dataclass(frozen=True)
class Definition:
    type: str
    key: str
    version: int
    data: dict
    path: str

    def text(self, name: str, within: dict | None = None):
        value = (within if within is not None else self.data).get(name)
        return Text(value) if value else ""


def _texts(where: str, value, *, required: bool = True) -> None:
    if value in (None, "") and not required:
        return
    if (
        not isinstance(value, dict)
        or set(value) != set(LANGUAGES)
        or not all(isinstance(v, str) and v.strip() for v in value.values())
    ):
        raise DefinitionError(f"{where}: a text needs exactly {', '.join(LANGUAGES)}, none empty")


def _check(path: Path, data: dict) -> Definition:
    where = path.name
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise DefinitionError(f'{where}: "format": {FORMAT} is missing')
    kind, key, version = data.get("type"), data.get("key"), data.get("version")
    if kind not in ("diary", "theme"):
        raise DefinitionError(f"{where}: unknown type {kind!r} (diary, theme)")
    if not isinstance(key, str) or not KEY.match(key) or path.stem != key:
        raise DefinitionError(f"{where}: the key must be lower case letters, digits, _ and match the file name")
    if not isinstance(version, int) or version < 1:
        raise DefinitionError(f"{where}: version is a whole number from 1")
    if not isinstance(data.get("icon"), str) or not ICON.match(data["icon"]):
        raise DefinitionError(f"{where}: icon is the name of a Lucide icon")
    for name in ("name", "description"):
        _texts(f"{where} {name}", data.get(name))
    if data.get("medical", "no") not in ("no", "candidate", "certified"):
        raise DefinitionError(f"{where}: medical is no, candidate or certified")
    if data.get("medical") == "certified" and not str(data.get("certificate", "")).strip():
        raise DefinitionError(f"{where}: a certified block names its certificate (class, notified body, version)")
    if kind == "diary":
        _texts(f"{where} purpose", data.get("purpose"))
        if data.get("data_area", "body") not in DATA_AREAS:
            raise DefinitionError(f"{where}: data_area is one of {DATA_AREAS}")
        if not all(isinstance(k, str) for k in data.get("requires", [])) or not isinstance(data.get("order", 0), int):
            raise DefinitionError(f"{where}: requires is a list of building block keys, order a whole number")
        questions = data.get("questions")
        if not isinstance(questions, list) or not questions:
            raise DefinitionError(f"{where}: a diary block needs questions")
        seen = set()
        for q in questions:
            qkey = q.get("key") if isinstance(q, dict) else None
            if not isinstance(qkey, str) or not KEY.match(qkey) or qkey in seen:
                raise DefinitionError(f"{where}: every question needs a key of its own")
            seen.add(qkey)
            if q.get("kind") not in KINDS or q.get("when") not in WHEN:
                raise DefinitionError(f"{where} {qkey}: kind is one of {KINDS}, when one of {WHEN}")
            if not isinstance(q.get("version", 1), int):
                raise DefinitionError(f"{where} {qkey}: version is a whole number")
            _texts(f"{where} {qkey} text", q.get("text"))
            _texts(f"{where} {qkey} label", q.get("label"))
            for anchor in ("low", "high"):
                _texts(f"{where} {qkey} {anchor}", q.get(anchor), required=q["kind"] in ("scale", "level"))
            if not isinstance(q.get("optional", False), bool):
                raise DefinitionError(f"{where} {qkey}: optional is true or false")
    else:
        modules = data.get("modules")
        if not isinstance(modules, list) or not modules or not all(isinstance(m, str) for m in modules):
            raise DefinitionError(f"{where}: a theme needs its building blocks (modules)")
        _texts(f"{where} for_whom", data.get("for_whom"))
        presets = data.get("presets", {})
        if not isinstance(presets, dict) or not all(
            isinstance(block, str)
            and isinstance(values, dict)
            and block in modules
            and all(isinstance(v, list) and all(isinstance(x, str) for x in v) for v in values.values())
            for block, values in presets.items()
        ):
            raise DefinitionError(f"{where}: presets are {{block of the theme: {{preset: [values]}}}}")
    return Definition(kind, key, version, data, str(path))


@cache
def load(folder: str | None = None) -> tuple[Definition, ...]:
    """All definitions in the folder, checked; sorted by file name."""
    base = Path(folder) if folder else FOLDER
    found = []
    for path in sorted(base.glob("*.json")) if base.is_dir() else []:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise DefinitionError(f"{path.name}: not valid JSON ({exc})") from exc
        found.append(_check(path, data))
    return tuple(found)


def of_type(kind: str) -> list[Definition]:
    """The definitions shipped in src/definitions and, if set, those of KINDLY_DEFINITIONS (a further folder: the
    tests' examples in tests/definitions)."""
    from django.conf import settings

    extra = getattr(settings, "KINDLY_DEFINITIONS", "")
    found = list(load()) + (list(load(extra)) if extra else [])
    keys = [d.key for d in found]
    if len(keys) != len(set(keys)):
        raise DefinitionError(f"a key is defined twice: {sorted(k for k in keys if keys.count(k) > 1)}")
    return [d for d in found if d.type == kind]
