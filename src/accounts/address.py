"""The question "du or Sie" as a form field (ADR-0111); the rules are in core.address."""

from core.address import FORMAL, FORMAL_ROLES, INFORMAL, POLITE, for_invited, html_language, language_for  # noqa: F401


def field(**kwargs):
    """The question with both forms side by side and nothing chosen (decision 5.2): the asking text itself names
    both, since kindly does not know yet which one fits."""
    from django import forms
    from django.utils.translation import gettext_lazy as _

    from .models import ADDRESS_CHOICES

    return forms.ChoiceField(
        label=_("How would you like %(brand)s to address you?"),
        widget=forms.RadioSelect,
        required=True,
        choices=ADDRESS_CHOICES,
        **kwargs,
    )
