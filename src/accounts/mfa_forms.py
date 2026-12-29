"""
The code field of the second login step, recognisable for password managers
(a password manager did not fill the TOTP code in).

allauth names the field just "code" with the label "Code". Password managers
look for "one-time-code" and for words like "otp" or "totp" in the name, id,
label and placeholder: the field keeps its name "code" (which allauth reads),
its id becomes "id_totp_code", the label and placeholder say what it is. No numeric keyboard and no length limit, since a
recovery code goes into the same field.
"""

from __future__ import annotations

from allauth.mfa.base.forms import AuthenticateForm, ReauthenticateForm
from allauth.mfa.webauthn.forms import AddWebAuthnForm
from django.utils.translation import gettext_lazy as _


class _OneTimeCode:
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "id_totp_%s")
        super().__init__(*args, **kwargs)
        field = self.fields["code"]
        field.label = _("One-time code (TOTP)")
        field.widget.attrs.update(
            {
                "autocomplete": "one-time-code",
                "placeholder": _("6-digit code from your authenticator app"),
                "autocapitalize": "off",
                "autocorrect": "off",
                "spellcheck": "false",
                "autofocus": True,
            }
        )
        field.help_text = _("Or one of your recovery codes.")


class TOTPAuthenticateForm(_OneTimeCode, AuthenticateForm):
    pass


class TOTPReauthenticateForm(_OneTimeCode, ReauthenticateForm):
    pass


class AddPasskeyForm(AddWebAuthnForm):
    """Adding a passkey (ADR-0078): it can sign in on its own by default,
    explained without jargon."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields.get("passwordless")
        if field is not None:
            field.initial = True
            field.label = _("Also use it to sign in without a password (passkey)")
            field.help_text = _(
                "Then the device asks for your fingerprint, face or PIN instead of your password. "
                "Without the tick it only serves as the second factor after your password."
            )
