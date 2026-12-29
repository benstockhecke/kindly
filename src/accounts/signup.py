"""
Signing up as a professional (ADR-0033): doctors, therapists, trainers ...
register themselves and say what they are. The profession is their own
statement; kindly cannot check it and says so wherever it is shown.

Professionals see only what people share with them (no own data, no data
sources). Personal accounts are still created by invitation unless
KINDLY_SIGNUP_OPEN is on; professional sign-up has its own switch,
KINDLY_PROFESSIONAL_SIGNUP_OPEN (off during the beta, ADR-0073: professionals come with an invitation link).
"""

from __future__ import annotations

from allauth.account.forms import SignupForm
from allauth.account.views import SignupView
from django import forms
from django.conf import settings
from django.utils.translation import gettext_lazy as _

from . import review
from .address import field as address_field
from .models import PROFESSIONS


class ProfessionalSignupForm(SignupForm):
    first_name = forms.CharField(
        label=_("Your name as people should see it"), max_length=60, help_text=_("For example “Dr. Anna Weber”.")
    )
    profession = forms.ChoiceField(label=_("Your profession"), choices=PROFESSIONS)
    organisation = forms.CharField(label=_("Practice or institution (optional)"), max_length=120, required=False)
    address = address_field()
    statement = forms.BooleanField(
        label=_(
            "I work in this profession. I know that %(brand)s shows my statement to "
            "the people who share data with me and that it is not checked."
        )
    )

    def save(self, request):
        user = super().save(request)  # made as a professional account (AccountAdapter.save_user, ADR-0142)
        user.first_name = self.cleaned_data["first_name"]
        user.profession = self.cleaned_data["profession"]
        user.organisation = self.cleaned_data.get("organisation", "")
        user.address, user.address_asked = self.cleaned_data["address"], True  # ADR-0111
        user.save(update_fields=["first_name", "profession", "organisation", "address", "address_asked"])
        review.hold(user, review.SELF_SIGNUP, request)  # always checked by the administration (ADR-0035)
        return user


class ProfessionalSignupView(SignupView):
    form_class = ProfessionalSignupForm
    template_name = "account/signup_professional.html"

    def dispatch(self, request, *args, **kwargs):
        request.kindly_professional_signup = True  # read by AccountAdapter.is_open_for_signup
        return super().dispatch(request, *args, **kwargs)


def professional_signup_open() -> bool:
    return getattr(settings, "KINDLY_PROFESSIONAL_SIGNUP_OPEN", False)
