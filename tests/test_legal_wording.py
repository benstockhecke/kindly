"""
Texts that would give kindly a medical purpose (test of 2026-12-07, R-04 to R-11; ADR-0106): package and
module names and descriptions, hints of the analyses and the assistant's system text must not promise to
recognise, monitor or treat diseases. The words come from tests/legal_terms.txt; an exception needs a reason.
"""

import re
from pathlib import Path

import pytest
from django.utils import translation

TERMS = [
    line.split("#")[0].strip()
    for line in (Path(__file__).with_name("legal_terms.txt")).read_text(encoding="utf-8").splitlines()
    if line.split("#")[0].strip()
]
# text -> why it may stay
ALLOWED = {
    "Krisenplan": "the person's own plan for a crisis, written by them (ADR-0050)",
}


def _bad(text: str) -> list[str]:
    found = []
    for term in TERMS:
        for match in re.finditer(term, text, re.IGNORECASE):
            before = text[max(0, match.start() - 12) : match.start()].lower()
            if "kein" in before or "nicht" in before or " no " in before:
                continue  # "makes no diagnoses", "keine Diagnose"
            found.append(match.group(0))
    return found


def _texts(language: str):
    """The texts as the person reads them. Read while the test runs, not while pytest collects: then the German
    catalogue is not loaded yet, and the test checked the English texts (found 2026-12-12)."""
    from core.modules import MODULES, PACKAGES

    with translation.override(language):
        for p in PACKAGES.values():
            yield f"package {p.key}", " ".join(str(x) for x in (p.name, p.description, p.for_whom))
        for m in MODULES.values():
            yield f"module {m.key}", " ".join(str(x) for x in (m.name, m.description, getattr(m, "purpose", "")))


@pytest.mark.parametrize("language", ["de", "de_Formal"])
def test_packages_and_modules_promise_no_diagnosis_or_treatment(language):
    texts = list(_texts(language))
    assert any("Schlaf" in text for _where, text in texts)  # really German
    bad = [(where, b) for where, text in texts for b in _bad(text) if b not in ALLOWED]
    assert bad == []


def test_the_assistant_names_an_emergency_first():
    """Since ADR-0144 (Ben: "Der Assistent soll frei in der Entscheidung sein") the assistant may recommend; an
    emergency is still named first, with the numbers."""
    from assistant.prompt import CHARACTER, NUDGE

    for text in (CHARACTER, NUDGE):
        assert "warning signs" not in text
    assert "sounds like an emergency, say so first" in CHARACTER and "112" in CHARACTER and "116 117" in CHARACTER


def test_clinical_areas_and_early_hints_and_professional_alerts_are_off_by_default(settings, db):
    """The three operator switches of AP 4 start switched off."""
    from django.conf import settings as conf

    from assistant.data import CLINICAL_AREAS, allowed_areas
    from core.modules import switched_off
    from home.widgets import pro_kinds

    assert not conf.KINDLY_ASSISTANT_CLINICAL_AREAS and not conf.KINDLY_MIND_EARLY_HINTS and not conf.KINDLY_PRO_ALERTS
    assert allowed_areas(["sleep", *CLINICAL_AREAS]) == {"sleep"}
    assert "early" in switched_off() and "notes" not in pro_kinds()
    settings.KINDLY_ASSISTANT_CLINICAL_AREAS = settings.KINDLY_MIND_EARLY_HINTS = settings.KINDLY_PRO_ALERTS = True
    assert allowed_areas(["lab"]) == {"lab"} and "early" not in switched_off() and "notes" in pro_kinds()


@pytest.mark.django_db
def test_without_the_switch_the_assistant_gets_no_clinical_tools(make_user):
    from assistant.data import AREAS, Tools
    from core.rls import ensure_subject, subject_context

    user = make_user("clinic@example.com")
    ensure_subject(user.subject_id)
    with subject_context(user.subject_id):
        names = {t["name"] for t in Tools(user.subject_id, list(AREAS)).available()}
    assert not names & {"get_medications", "get_diary_notes"}


def _visible_text(html: str) -> str:
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


@pytest.mark.django_db
def test_the_public_pages_promise_no_diagnosis_or_treatment():
    """Zielgruppen Z0.4: the pages for target groups and for professionals, as a visitor reads them (HWG, MDR)."""
    from django.test import Client
    from django.urls import reverse

    from core.modules import offered_packages
    from public.pages import PAGES

    client = Client()
    urls = [reverse("public:topic", args=[k]) for k in PAGES if k in offered_packages()]
    urls.append(reverse("public:professionals"))
    with translation.override("de"):
        for url in urls:
            text = _visible_text(client.get(url, HTTP_ACCEPT_LANGUAGE="de").content.decode())
            bad = [b for b in _bad(text) if b not in ALLOWED]
            assert not bad, f"{url}: {bad}"


def test_the_texts_of_all_public_pages_also_behind_switches():
    """The page texts of topics an operator switch holds back are checked too."""
    from public.pages import PAGES, PROMISES

    with translation.override("de"):
        for page in PAGES.values():
            text = " ".join(str(x) for x in (page.title, page.lead, page.pros, *page.points, *PROMISES))
            bad = [b for b in _bad(text) if b not in ALLOWED]
            assert not bad, f"{page.key}: {bad}"


def test_the_switches_of_the_target_groups_are_off_by_default():
    """Zielgruppen (Rahmen): risky parts behind operator switches, off until a lawyer has looked at them; each one
    is named in docs/zweckbestimmung.md."""
    from pathlib import Path

    from django.conf import settings as conf

    doc = (Path(__file__).resolve().parent.parent / "docs" / "zweckbestimmung.md").read_text(encoding="utf-8")
    for name in SWITCHES:
        assert getattr(conf, name) is False, name
        assert f"`{name}`" in doc, name


SWITCHES = (
    "KINDLY_HEADACHE_TRIGGER_HINTS",
    "KINDLY_MED_EFFECT_VIEWS",
    "KINDLY_PACING_HINTS",
    "KINDLY_RECOVERY",
    "KINDLY_GLUCOSE",
    "KINDLY_LICENSED_QUESTIONNAIRES",
    "KINDLY_TRAINING_ADAPT",
    "KINDLY_ASSISTANT_CLINICAL_AREAS",
    "KINDLY_MIND_EARLY_HINTS",
    "KINDLY_PRO_ALERTS",
    "KINDLY_UNCERTIFIED_MEDICAL",
)
