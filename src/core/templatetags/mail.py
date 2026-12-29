"""{% mail_footer %}: one footer for every email kindly sends (design review 2026-12-08, DR-26), so real mails
from kindly are recognisable: the name kindly, the operator and the promise that no health data is inside."""

from django import template
from django.conf import settings
from django.utils.translation import gettext as _

register = template.Library()


@register.simple_tag
def mail_footer() -> str:
    operator = settings.KINDLY_OPERATOR
    who = " · ".join(x for x in (operator.get("name"), operator.get("email")) if x)
    lines = ["-- ", "kindly" + (f" · {_('Operator')}: {who}" if who else ""), _("This email contains no health data.")]
    return "\n".join(lines)
