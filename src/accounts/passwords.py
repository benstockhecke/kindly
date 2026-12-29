"""
Context-specific words that must not appear in passwords (ASVS 6.1.2, 6.2.11).

Attackers try the name of the service and its obvious themes first. The list
is documented in docs/asvs-l2.md; extend it here when new sources or names
come up. The check ignores case and common letter substitutions
("K1ndly", "g4rm!n"), and also catches the words inside longer passwords.
"""

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _

CONTEXT_WORDS = (
    # The service and its environment
    "kindly",
    "kindlydev",
    # Themes of the service
    "gesundheit",
    "health",
    "fitness",
    "training",
    "schlaf",
    "sleep",
    # Sources and devices
    "hevy",
    "garmin",
    "resmed",
    "airsense",
    "aircurve",
    "cpap",
    # Words people use for passwords on any service
    "passwort",
    "password",
    "kennwort",
    "geheim",
    "secret",
    "admin",
    "login",
    "anmelden",
)

SUBSTITUTIONS = str.maketrans(
    {
        "0": "o",
        "1": "i",
        "!": "i",
        "|": "i",
        "3": "e",
        "4": "a",
        "@": "a",
        "5": "s",
        "$": "s",
        "7": "t",
        "+": "t",
        "8": "b",
        "9": "g",
    }
)


def normalised(password: str) -> str:
    text = password.lower().translate(SUBSTITUTIONS)
    return "".join(ch for ch in text if ch.isalnum())


class ContextWordValidator:
    def validate(self, password, user=None):
        text = normalised(password)
        # "1" may also stand for "l": try both readings.
        variants = {text, password.lower().translate(SUBSTITUTIONS | str.maketrans({"1": "l", "|": "l"}))}
        variants = {"".join(ch for ch in v if ch.isalnum()) for v in variants}
        for word in CONTEXT_WORDS:
            if any(word in v for v in variants):
                raise ValidationError(
                    _(
                        "The password must not contain words related to %(brand)s or its data sources, such as “%(word)s”."
                    ),
                    code="password_context_word",
                    params={"word": word},
                )

    def get_help_text(self):
        return _("Your password must not contain words related to %(brand)s or its data sources.")
