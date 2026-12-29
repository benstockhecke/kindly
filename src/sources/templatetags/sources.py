from django import template
from django.utils.translation import gettext

register = template.Library()


@register.filter
def source_message(message: str) -> str:
    """Translate a stored status or error message (marked with gettext_noop)."""
    return gettext(message) if message else ""


@register.filter
def source_time(value):
    """An ISO time kept in a connection's options (ADR-0140) as a datetime for the date filter."""
    from django.utils.dateparse import parse_datetime

    return parse_datetime(value) if isinstance(value, str) else value
