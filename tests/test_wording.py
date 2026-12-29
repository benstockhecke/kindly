"""
The connections in plain German (request, 2026-12-12: texts that "grammatikalisch und inhaltlich keinen Sinn ergeben"):
every value has its own words in a sentence, with its article and without a time of its own. Synthetic findings.
"""

from __future__ import annotations

import pytest
from django.utils import translation

from analysis import wording


@pytest.fixture(autouse=True)
def german():
    with translation.override("de"):
        yield


@pytest.mark.django_db
def test_every_value_of_the_analyses_has_words_for_a_sentence():
    from analysis.data import feature_catalogue

    built_in = [c for c in feature_catalogue() if not c.startswith("obs:kindly:def.")]  # defined blocks: below
    missing = [c for c in built_in if c not in wording.SUBJECT and c not in wording.YES_NO]
    assert missing == []
    assert (
        wording.subject("obs:kindly:def.tinnitus.loudness", "Tinnitus, Lautstärke") == "der Wert „Tinnitus, Lautstärke“"
    )


def test_the_words_have_an_article_and_no_time_of_their_own():
    for code, words in wording.SUBJECT.items():
        assert words.split()[0] in {"der", "die", "das"}, code
        assert "in der Nacht" not in words and words.split()[-1] != "Nacht", code  # the sentence says when


def _finding(x, y, effect, when, first_word, second_word, **more):
    return {"first_code": x, "second_code": y, "effect": effect, "when": when, "share": 68,
            "first_word": first_word, "second_word": second_word, "first": x, "second": y, **more}  # fmt: skip


def test_the_sentences_of_bens_screenshot():
    f = _finding("derived:cpap_share", "obs:kindly:hrv.night_rmssd", -0.4, "in derselben Nacht", "höher", "niedriger")
    assert str(wording.sentence(f)) == (
        "Wenn <strong>der Anteil des Schlafs mit CPAP-Maske</strong> höher war als sonst, war <strong>die HRV</strong> "
        "in derselben Nacht öfter niedriger als sonst: an etwa 68 von 100 solchen Tagen."
    )
    numbers = str(wording.numbers(f, "35", "42", "ms"))
    assert numbers == (
        "Die HRV lag im Schnitt bei <strong>35 ms</strong>, wenn der Anteil des Schlafs mit CPAP-Maske hoch war, und "
        "bei 42 ms, wenn der Wert niedrig war."
    )


def test_counted_values_yes_no_days_and_several_values():
    steps = _finding("obs:loinc:41950-7", "obs:kindly:sleep.deep", 0.3, "in der folgenden Nacht", "mehr", "länger")
    assert str(wording.sentence(steps)).startswith(
        "Wenn mehr Schritte gegangen wurden als sonst, war <strong>der Tiefschlaf</strong> in der folgenden Nacht öfter "
        "länger als sonst"
    )
    training = _finding(
        "derived:training_day", "obs:kindly:hrv.night_rmssd", -0.2, "in der folgenden Nacht", "ja", "niedriger"
    )
    assert str(wording.sentence(training)).startswith(
        "Wenn an dem Tag trainiert wurde, war <strong>die HRV</strong> in der folgenden Nacht öfter niedriger"
    )
    both = _finding(
        "obs:kindly:energy.total", "obs:kindly:sleep.rem", -0.2, "in der folgenden Nacht", "höher", "kürzer",
        first_codes=["obs:kindly:energy.total", "obs:kindly:energy.active"],
        firsts=["Energieverbrauch gesamt", "Energieverbrauch durch Bewegung"],
    )  # fmt: skip
    assert str(wording.sentence(both)).startswith(
        "Wenn <strong>der gesamte Energieverbrauch und der Energieverbrauch durch Bewegung</strong> höher waren"
    )
    assert (
        str(wording.also("obs:kindly:sleep.score", "", "niedriger"))
        == "Die Schlafbewertung war dabei ebenfalls niedriger."
    )


def test_four_parts_per_value_by_rule_or_by_hand():
    assert wording.clauses("obs:kindly:body.pain")[0] == "der Schmerz stärker war als sonst"  # felt: stärker
    assert wording.clauses("obs:kindly:sleep.deep", "länger")[3] == "war der Tiefschlaf {when} öfter kürzer als sonst"
    assert (
        wording.clauses("obs:kindly:illness.chest")[2]
        == "waren die Beschwerden an Brust und Lunge {when} öfter stärker als sonst"
    )
    assert wording.clauses("derived:sleep_onset")[0] == "später eingeschlafen wurde als sonst"  # by hand
    for code, parts in wording.OVERRIDE.items():
        assert len(parts) == 4 and "{when}" in parts[2] and "{when}" in parts[3], code


def test_values_measured_now_and_then_are_not_paired_day_by_day():
    from types import SimpleNamespace

    from analysis.pairs import classify

    features = {"obs:loinc:2951-2": SimpleNamespace(family="lab"), "obs:loinc:8480-6": SimpleNamespace(family="vitals")}
    assert classify(features, "obs:loinc:2951-2", "obs:loinc:8480-6", 1) == "skip"  # sodium (a laboratory value)
    assert classify(features, "obs:kindly:skinfold.triceps", "obs:kindly:weather.temp_min", 0) == "skip"


def test_another_language_keeps_the_templates():
    with translation.override("en"):
        assert (
            wording.sentence(_finding("obs:loinc:41950-7", "obs:kindly:sleep.deep", 0.3, "", "more", "longer")) is None
        )
