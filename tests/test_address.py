"""
Du or Sie (design review 2026-12-08, decision 5.2, ADR-0111). Synthetic accounts only.
"""

import re

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client
from django.urls import reverse

from conftest import login
from core import formal_catalogue as catalogue

pytestmark = pytest.mark.django_db
User = get_user_model()

INFORMAL = re.compile(r"\b([Dd]u|[Dd]ich|[Dd]ir|[Dd]ein(?:e|en|em|er|es)?)\b")
# the question itself shows both forms side by side (decision 5.2)
BOTH = (
    "Wie möchtest du angesprochen werden?",
    "Wie soll %(brand)s dich ansprechen?",
    "„Möchtest du …?“",
    "„du“",
    "„Sie“",
)
# "Sie" in the middle of a sentence is the formal address; at the start it can be "they"
FORMAL = re.compile(r"(?<![.!?:„»]\s)(?<!^)\b(Sie|Ihnen|Ihr|Ihre|Ihren|Ihrem|Ihrer|Ihres)\b")


def _visible(html: str) -> str:
    """The text a person reads: no scripts, tags or attribute values."""
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def _around(match, text):
    return match and text[max(0, match.start() - 80) : match.end() + 30]


def _without_both(text: str) -> str:
    for phrase in BOTH:
        text = text.replace(phrase, "")
    return text


def test_the_formal_catalogue_translates_every_message():
    """No gaps: every message of the German catalogue has its formal version."""
    german = {catalogue.key_of(e) for e in catalogue.parse(catalogue.GERMAN.read_text()) if not catalogue.obsolete(e)}
    formal = {
        catalogue.key_of(e): catalogue.strings(e)
        for e in catalogue.parse(catalogue.FORMAL.read_text())
        if not catalogue.obsolete(e)
    }
    assert german - set(formal) == set()
    empty = [k for k, forms in formal.items() if k and not all(forms)]
    assert empty == []


def test_the_formal_catalogue_never_says_du():
    found = []
    for e in catalogue.parse(catalogue.FORMAL.read_text())[1:]:
        for text in catalogue.strings(e):
            if INFORMAL.search(_without_both(text or "")):
                found.append(catalogue.value(e, "msgid"))
    assert found == []


def _account(email, address, *, professional=False):
    from allauth.account.models import EmailAddress

    from accounts.legal import CONSENT_VERSION

    user = User.objects.create_user(
        email=email,
        password="Synthetic-Pass-2026!",
        health_consent_version=CONSENT_VERSION,
        address=address,
        address_asked=True,
        welcomed=True,
        modules_chosen=True,
        first_name="Kim",
        official_name="Kim Synthetic",
        account_type="professional" if professional else "person",
    )
    if professional:
        user.profession, user.review = "doctor", "approved"
        user.save()
    EmailAddress.objects.create(user=user, email=email, primary=True, verified=True)
    client = Client()
    login(client, email, "Synthetic-Pass-2026!")
    return user, client


def test_sie_everywhere_for_an_account_that_chose_it():
    """The start page, the professional view and a mail: no du for Sie, no Sie for du."""
    _person, client = _account("sie@example.com", "sie")
    page = _without_both(_visible(client.get(reverse("home"), follow=True).content.decode()))
    assert not INFORMAL.search(page), _around(INFORMAL.search(page), page)
    assert '<html lang="de"' in client.get(reverse("home"), follow=True).content.decode()
    _pro, pro_client = _account("dr.sie@example.com", "sie", professional=True)
    care = _visible(pro_client.get(reverse("care:index"), follow=True).content.decode())
    assert not INFORMAL.search(care), _around(INFORMAL.search(care), care)
    Client().post(reverse("account_reset_password"), {"email": "sie@example.com"})
    body = mail.outbox[-1].body + mail.outbox[-1].subject
    assert not INFORMAL.search(body) and ("Sie" in body or "Ihr" in body)


def test_du_stays_du():
    _person, client = _account("du@example.com", "du")
    page = _visible(client.get(reverse("home"), follow=True).content.decode())
    assert not FORMAL.search(_without_both(page)), _around(FORMAL.search(_without_both(page)), _without_both(page))
    Client().post(reverse("account_reset_password"), {"email": "du@example.com"})
    assert "dein" in mail.outbox[-1].body or "du" in mail.outbox[-1].body


def test_a_professional_must_choose_when_signing_up(settings):
    """No preselection: without a choice the form says what is missing."""
    from accounts.signup import ProfessionalSignupForm

    data = {
        "email": "neu.pro@example.com",
        "password1": "Synthetic-Pass-2026!",
        "password2": "Synthetic-Pass-2026!",
        "first_name": "Dr. Synthetic",
        "profession": "doctor",
        "statement": "on",
    }
    form = ProfessionalSignupForm(data=data)
    assert not form.is_valid() and "address" in form.errors
    assert "checked" not in str(form["address"])
    assert ProfessionalSignupForm(data={**data, "address": "sie"}).is_valid()


def test_professionals_from_before_are_asked_once():
    pro, client = _account("dr.alt@example.com", "du", professional=True)
    pro.address_asked = False
    pro.save()
    response = client.get(reverse("care:index"))
    assert response.status_code == 302 and response.url == reverse("address_choice")
    client.post(reverse("address_choice"), {"address": "sie"})
    pro.refresh_from_db()
    assert pro.address == "sie" and pro.address_asked
    assert client.get(reverse("care:index")).status_code == 200


def test_invited_doctors_get_sie_until_they_choose():
    from accounts.address import for_invited, language_for

    assert for_invited(True) == "sie" and for_invited(False, "doctor") == "sie" and for_invited(False, "friend") == "du"
    assert language_for(User(address="sie")) == "de-formal" and language_for(User(address="du")) == "de"
