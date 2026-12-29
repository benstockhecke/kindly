"""{{ "account:locked"|badge }}: the class of a state's badge in the administration (core.administration, AP5)."""

from django import template

from core.administration import badge_class

register = template.Library()


@register.filter
def badge(key) -> str:
    return badge_class(str(key))
