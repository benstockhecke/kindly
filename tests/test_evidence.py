"""
Connections backed by qualified studies (ADR-0156): the file, the tables, the discovery's own family of
pre-specified tests, and how the pages and the assistant show them. Data are synthetic.
"""

import numpy as np
import pandas as pd
import pytest

from analysis import evidence, methods
from analysis.evidence import Rule

pytestmark = pytest.mark.django_db


def test_the_file_is_complete_and_names_only_known_values():
    from analysis.data import feature_catalogue
    from analysis.features import FAMILY_NAMES

    entries = evidence.entries()
    assert entries, "analysis/evidence.json is empty"
    assert evidence.check(entries) == []
    features = feature_catalogue()
    families = set(FAMILY_NAMES) | {f.family for f in features.values()}
    unknown = sorted(
        {c for e in entries for c in (*e["first"], *e["second"]) if c not in features and c not in families}
    )
    assert unknown == []
    for entry in entries:
        assert all(0 <= lag <= 7 for lag in entry.get("lags", [])), entry["key"]
        words = set(entry["claim_de"].lower().replace(",", " ").replace(".", " ").split())
        assert not words & {"du", "dich", "dir", "dein", "deine", "deinen", "deiner"}, entry[
            "key"
        ]  # no form of address


def test_the_tables_hold_the_file_and_loading_again_changes_nothing():
    from analysis.models import Evidence, Study

    count = len(evidence.entries())
    assert Evidence.objects.count() == count  # loaded after migrate
    from conftest import db_role

    with db_role("kindly_owner"):
        evidence.load()  # as after a migrate: the processes only read
    assert Evidence.objects.count() == count and Study.objects.count() >= count // 3
    rule = evidence.rules()[0]
    assert rule.studies and all(s["url"].startswith("https://doi.org/10.") for s in rule.studies)


def _rule(**kw):
    base = {
        "key": "x_to_y",
        "first": frozenset({"a"}),
        "second": frozenset({"b"}),
        "lags": (1,),
        "ordered": True,
        "direction": 1,
        "timescale": "day",
        "claim_en": "More a, more b the next day.",
        "claim_de": "Mehr a, am nächsten Tag mehr b.",
        "studies": (
            {
                "citation": "Synthetic 2020",
                "title": "T",
                "year": 2020,
                "kind": "meta",
                "kind_name": "Metaanalyse",
                "url": "https://doi.org/10.1/x",
                "finding": "f",
            },
        ),
    }
    base.update(kw)
    return Rule(**base)


def test_a_rule_matches_its_pair_its_delay_and_its_order():
    rule = _rule()
    assert rule.matches(None, None, 1, "a", "b")
    assert not rule.matches(None, None, 2, "a", "b")  # another delay
    assert not rule.matches(None, None, 1, "b", "a")  # the wrong order
    assert rule.matches(None, None, 0, "b", "a") is False  # lag 0 is not among its delays
    same_day = _rule(lags=(0,))
    assert same_day.matches(None, None, 0, "b", "a")  # the same day has no order
    slow = _rule(lags=(), ordered=False)
    assert slow.matches(None, None, 3, "b", "a")


def test_a_backed_pair_is_tested_in_its_own_family_and_survives_where_thousands_of_tries_would_hide_it():
    rng = np.random.default_rng(11)
    days = 150
    index = pd.date_range("2026-01-01", periods=days, freq="D")
    a = rng.normal(size=days)
    b = 0.22 * np.roll(a, 1) + rng.normal(size=days)
    b[0] = np.nan
    columns = {"a": a, "b": b, **{f"n{i}": rng.normal(size=days) for i in range(30)}}
    frame = pd.DataFrame(columns, index=index)
    families = {c: c for c in frame.columns}
    blind = methods.discover(frame, families, max_lag=1, fdr=0.1)
    assert not any(f["x"] == "a" and f["y"] == "b" and f["lag"] == 1 for f in blind["findings"])
    known = (_rule(),)
    told = methods.discover(
        frame,
        families,
        max_lag=1,
        fdr=0.1,
        prior=lambda x, y, lag: [(r.key, r.direction) for r in evidence.matching(known, {}, x, y, lag)],
    )
    [found] = [f for f in told["findings"] if f["x"] == "a" and f["y"] == "b" and f["lag"] == 1]
    assert found["evidence"] == ["x_to_y"] and told["backed_tests"] == 1


def test_the_page_says_backed_or_the_other_way_with_the_sources(monkeypatch):
    from django.utils import translation

    from analysis import present

    monkeypatch.setattr(evidence, "rules", lambda: (_rule(),))
    with translation.override("de"):
        same = present.finding({"x": "a", "y": "b", "lag": 1, "effect": 0.3, "low": 0.1, "high": 0.5}, {})
        other = present.finding({"x": "a", "y": "b", "lag": 1, "effect": -0.3, "low": -0.5, "high": -0.1}, {})
    assert same["backed"][0]["agrees"] is True and same["backed"][0]["claim"] == "Mehr a, am nächsten Tag mehr b."
    assert other["backed"][0]["agrees"] is False
    from django.template.loader import render_to_string

    with translation.override("de"):
        html = render_to_string("analysis/_finding.html", {"f": {**same, "firsts": ["a"], "seconds": ["b"]}})
    assert "durch Studien belegt" in html and "https://doi.org/10.1/x" in html
