from django import template
from django.utils import formats
from django.utils.translation import gettext as _

register = template.Library()


@register.filter
def strength(effect):
    """Plain words for a standardised effect (about -1..1, read like a correlation)."""
    if effect is None:
        return ""
    size = abs(effect)
    if size < 0.1:
        return _("very weak")
    if size < 0.3:
        return _("weak")
    if size < 0.5:
        return _("moderate")
    return _("clear")


@register.filter
def delay(lag):
    lag = int(lag or 0)
    if lag == 0:
        return _("on the same day")
    if lag == 1:
        return _("one day later")
    return _("%(n)s days later") % {"n": lag}


@register.filter
def num(value, decimals=2):
    if value is None:
        return "–"
    return formats.number_format(round(float(value), int(decimals)), int(decimals))


@register.filter
def pvalue(value):
    if value is None:
        return "–"
    if value < 0.001:
        return "< " + formats.number_format(0.001, 3)
    return formats.number_format(round(value, 3), 3)


# German sentences with the values' own words (analysis/wording.py, request, 2026-12-12; "" in another language, where
# the templates' own sentences stand
@register.simple_tag
def finding_sentence(f):
    from analysis import wording

    return wording.sentence(f) or ""


@register.simple_tag
def follow_sentence(x):
    from analysis import wording

    return wording.also(x.get("code", ""), x.get("name", ""), x.get("word", "")) or ""


@register.simple_tag
def numbers_sentence(f, picture):
    from analysis import wording

    if not picture:
        return ""
    dots = picture["dots"]
    return wording.numbers(f, dots[2]["value"], dots[0]["value"], picture.get("unit", "")) or ""
