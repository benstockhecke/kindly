from django import template

from core.brand import name

register = template.Library()


@register.simple_tag
def brand_name():
    """The product's name where no context processor runs (the error page 500)."""
    return name()
