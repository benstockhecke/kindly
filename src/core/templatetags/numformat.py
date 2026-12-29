"""{{ value|num }} and {{ value|num:concept.decimals }}: numbers as kindly shows them (core.numbers.shown, DR-16)."""

from django import template

from core.numbers import shown

register = template.Library()


@register.filter
def num(value, decimals=None):
    if decimals in (None, ""):
        return shown(value)
    try:
        return shown(value, int(decimals))
    except (TypeError, ValueError):
        return shown(value)
