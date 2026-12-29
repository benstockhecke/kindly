from django import template

from health.units import label

register = template.Library()


@register.filter
def unit(code):
    """{{ concept.unit|unit }}: a UCUM code as people read it (health/units.py)."""
    return label(code)


@register.filter
def shown_unit(concept):
    """{{ concept|shown_unit }}: the unit after a value, empty where the value carries it ("7 h 30 min")."""
    from health.units import shown_unit as unit_after

    return unit_after(concept.unit, concept.code)


@register.filter
def amount(value, concept):
    """{{ value|amount:concept }}: a number as health.views.fmt shows it (durations in hours and minutes)."""
    from health.views import fmt

    if value is None or value == "":
        return ""
    return fmt(float(value), concept)


@register.simple_tag(takes_context=True)
def axis_setup(context):
    """The person's chart axes and where to keep changes (ADR-0120), for chartkit.axisControl."""
    from django.middleware.csrf import get_token
    from django.urls import reverse
    from django.utils.html import json_script

    request = context.get("request")
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated or not getattr(user, "subject_id", None):
        return ""
    from health.views import axes_of

    return json_script(
        {"axes": axes_of(user.subject_id), "url": reverse("health:axes"), "csrf": get_token(request)}, "axis-setup"
    )


@register.filter
def hours_text(hours):
    """{{ attack.hours|hours_text }}: a duration in hours as people read it ("5 h", "2 h 30 min")."""
    from health.units import minutes_text

    try:
        return minutes_text(float(hours) * 60)
    except (TypeError, ValueError):
        return ""
