"""
Connections between values that qualified studies establish (ADR-0156; request, 2026-12-10: "Recherchiere einmal zu
allen Werten Zusammenhänge, die mittels qualifizierter Studien belegt werden können. Berücksichtige das bei den
Analysen und lege die Studien in der Datenbank dafür ab.").

* ``evidence.json`` (next to this file) is the source: every connection with the studies behind it, each study
  checked against its DOI. ``load`` writes it into the tables ``analysis_evidence`` and ``analysis_study`` after
  every migrate; connections no longer in the file are removed.
* The discovery (recipe "discover") tests the pairs these connections name as a family of its own, decided
  before it looks at the data: a pre-specified hypothesis is not one of thousands of tries, so it is held to the
  false discovery rate within its own family (Benjamini & Hochberg 1995; separate families, Efron 2008).
* The result pages show such a finding as "backed by studies", with the sources, and say so when the person's
  data point the other way.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

SOURCE = Path(__file__).with_name("evidence.json")
KINDS = ("meta", "review", "guideline", "rct", "cohort")


@dataclass(frozen=True)
class Rule:
    key: str
    first: frozenset
    second: frozenset
    lags: tuple
    ordered: bool
    direction: int
    timescale: str
    claim_en: str
    claim_de: str
    studies: tuple  # dicts: citation, title, year, kind, url, finding

    def _on(self, side, feature, code) -> bool:
        return code in side or (feature is not None and feature.family in side)

    def matches(self, x, y, lag: int, x_code: str, y_code: str) -> bool:
        """Whether X with Y ``lag`` days later is this connection (in any direction of the effect)."""
        if self.lags and lag not in self.lags:
            return False
        forward = self._on(self.first, x, x_code) and self._on(self.second, y, y_code)
        backward = self._on(self.first, y, y_code) and self._on(self.second, x, x_code)
        # the same day has no order: either way round
        return forward or (backward and (not self.ordered or lag == 0))

    def claim(self) -> str:
        from django.utils.translation import get_language

        return self.claim_de if (get_language() or "").startswith("de") else self.claim_en


def check(entries: list) -> list[str]:
    """What is wrong with the file's entries (empty: fine). Codes are checked by the test against the catalogue."""
    problems, keys, dois = [], set(), {}
    for entry in entries:
        key = entry.get("key", "")
        if not key or key in keys:
            problems.append(f"key missing or twice: {key!r}")
        keys.add(key)
        if not entry.get("first") or not entry.get("second"):
            problems.append(f"{key}: a side is empty")
        if entry.get("direction") not in (-1, 1):
            problems.append(f"{key}: direction must be -1 or 1")
        if entry.get("timescale") not in ("day", "weeks", "long-term"):
            problems.append(f"{key}: timescale")
        if not entry.get("claim_en") or not entry.get("claim_de"):
            problems.append(f"{key}: claim missing")
        if not entry.get("studies"):
            problems.append(f"{key}: no study")
        for study in entry.get("studies", []):
            if (
                not str(study.get("doi", "")).startswith("10.")
                or study.get("kind") not in KINDS
                or not study.get("title")
                or not study.get("year")
                or not study.get("verified")
            ):
                problems.append(f"{key}: study {study.get('doi')!r} incomplete or not verified")
            dois.setdefault(study.get("doi", "").lower(), study)
    return problems


def entries() -> list:
    return json.loads(SOURCE.read_text(encoding="utf-8")) if SOURCE.exists() else []


def load(using: str = "data") -> int:
    """Write the file into the tables (idempotent): every connection and study as in the file."""
    from django.db import transaction

    from .models import Evidence, Study

    found = entries()
    problems = check(found)
    if problems:
        raise ValueError("analysis/evidence.json: " + "; ".join(problems[:5]))
    with transaction.atomic(using=using):
        for entry in found:
            studies = []
            for s in entry["studies"]:
                study, _created = Study.objects.using(using).update_or_create(
                    doi=s["doi"].lower(),
                    defaults={
                        "pmid": str(s.get("pmid") or ""),
                        "kind": s["kind"],
                        "citation": s.get("citation", "")[:300],
                        "title": s["title"],
                        "year": int(s["year"]),
                        "population": s.get("population", ""),
                        "finding": s.get("finding", ""),
                    },
                )
                studies.append(study)
            evidence, _created = Evidence.objects.using(using).update_or_create(
                key=entry["key"],
                defaults={
                    "first": entry["first"],
                    "second": entry["second"],
                    "lags": entry.get("lags") or [],
                    "ordered": bool(entry.get("ordered", True)),
                    "direction": entry["direction"],
                    "timescale": entry["timescale"],
                    "claim_en": entry["claim_en"],
                    "claim_de": entry["claim_de"],
                },
            )
            evidence.studies.set(studies)
        Evidence.objects.using(using).exclude(key__in=[e["key"] for e in found]).delete()
        Study.objects.using(using).filter(evidence__isnull=True).delete()
    _cache.clear()
    return len(found)


_cache: dict = {}


def rules() -> tuple[Rule, ...]:
    """The connections from the database, once per process and version of the table."""
    from django.db.models import Count, Max

    from .models import Evidence

    mark = Evidence.objects.aggregate(n=Count("id"), at=Max("updated_at"))
    stamp = (mark["n"], mark["at"])
    if _cache.get("stamp") != stamp:
        found = []
        for e in Evidence.objects.prefetch_related("studies").order_by("key"):
            found.append(
                Rule(
                    e.key,
                    frozenset(e.first),
                    frozenset(e.second),
                    tuple(e.lags),
                    e.ordered,
                    e.direction,
                    e.timescale,
                    e.claim_en,
                    e.claim_de,
                    tuple(
                        {
                            "citation": s.citation,
                            "title": s.title,
                            "year": s.year,
                            "kind": s.kind,
                            "kind_name": str(s.get_kind_display()),
                            "url": s.url,
                            "finding": s.finding,
                        }
                        for s in sorted(e.studies.all(), key=lambda s: KINDS.index(s.kind))
                    ),
                )
            )
        _cache.update(stamp=stamp, rules=tuple(found))
    return _cache["rules"]


def version(found=None) -> str:
    """A short mark of the connections a discovery was run with (kept in its result)."""
    found = rules() if found is None else found
    return hashlib.sha256("|".join(r.key for r in found).encode()).hexdigest()[:12]


def matching(found, features: dict, x_code: str, y_code: str, lag: int) -> list[Rule]:
    x, y = features.get(x_code), features.get(y_code)
    return [r for r in found if r.matches(x, y, lag, x_code, y_code)]


def describe(found_rules, effect: float | None = None) -> list[dict]:
    """For the pages and the assistant: what the studies say, whether the person's data agree, the sources."""
    return [
        {
            "key": r.key,
            "claim": r.claim(),
            "timescale": r.timescale,
            "studies": list(r.studies),
            "agrees": None if effect is None else (effect > 0) == (r.direction > 0),
        }
        for r in found_rules
    ]
