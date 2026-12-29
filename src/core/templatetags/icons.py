"""{% icon "pill" %}: a Lucide icon from the sprite (ADR-0058). Decorative
next to a word (aria-hidden); with ``label`` it names itself."""

from django import template
from django.templatetags.static import static
from django.utils.html import format_html

register = template.Library()


@register.simple_tag
def icon(name: str, label: str = "", cls: str = ""):
    href = f"{static('icons/sprite.svg')}#i-{name}"
    if label:
        return format_html(
            '<svg class="icon {}" role="img" aria-label="{}"><use href="{}"></use></svg>', cls, label, href
        )
    return format_html(
        '<svg class="icon {}" aria-hidden="true" focusable="false"><use href="{}"></use></svg>', cls, href
    )


@register.simple_tag
def source_mark(found: dict | None):
    """The mark of a value's source (health.marks.mark): logo or icon, the
    name for screen readers and as tooltip, a sparkle when AI was involved."""
    from django.utils.translation import gettext as _

    if not found:
        return ""
    title = found["label"] + (" · " + _("with AI") if found.get("ai") else "")
    if found.get("logo"):
        picture = format_html('<img class="source-mark-logo" src="{}" alt="" width="16" height="16">', found["logo"])
    else:
        picture = icon(found["icon"])
    ai = icon("sparkles", cls="source-mark-ai") if found.get("ai") else ""
    return format_html(
        '<span class="source-mark" title="{}">{}{}<span class="visually-hidden">{}</span></span>',
        title,
        picture,
        ai,
        title,
    )
