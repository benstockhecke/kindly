"""
A form of the server, described for the app (ADR-0162, addendum 2026-12-12): which fields it has, what they are
called, what may be chosen, what is in them and what is wrong with them. Forms whose fields depend on the account
and on rules of the server (a share, the profile) stay Django forms: one place decides which fields there are and
checks them. The app shows what it is told (frontend/src/ui/ServerForm.tsx) and sends back the values; it never
validates itself.

``describe(form)`` after ``form.is_valid()`` carries the errors; ``post(values)`` turns what the app sent into what
a form reads (``request.POST``).
"""

from __future__ import annotations

from django import forms
from django.http import QueryDict
from ninja import Schema


class FormChoice(Schema):
    value: str
    label: str


class FormField(Schema):
    name: str
    label: str
    kind: str  # "text", "email", "number", "date", "password", "textarea", "checkbox", "radio", "select", "checks", "file", "hidden"
    required: bool
    help: str
    choices: list[FormChoice]
    value: str  # for "checkbox": "on" or ""; for "checks": see ``values``
    values: list[str]  # the ticked ones of "checks"
    errors: list[str]
    max_length: int | None = None


class FormState(Schema):
    """A form as it stands: its fields, and what is wrong that belongs to no single field."""

    fields: list[FormField]
    errors: list[str]


def _kind(field) -> str:
    widget = field.field.widget
    if isinstance(widget, forms.HiddenInput):
        return "hidden"
    if isinstance(widget, forms.CheckboxSelectMultiple) or isinstance(field.field, forms.MultipleChoiceField):
        return "checks"
    if isinstance(widget, forms.RadioSelect):
        return "radio"
    if isinstance(widget, forms.Select):
        return "select"
    if isinstance(widget, forms.CheckboxInput):
        return "checkbox"
    if isinstance(widget, forms.Textarea):
        return "textarea"
    if isinstance(widget, forms.FileInput):
        return "file"
    if isinstance(widget, forms.PasswordInput):
        return "password"
    return {"email": "email", "number": "number", "date": "date"}.get(getattr(widget, "input_type", ""), "text")


def _text(value) -> str:
    if value is None or value is False:
        return ""
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def describe(form) -> dict:
    """The form's fields in their order, with what stands in them now (sent values, else the initial ones)."""
    fields = []
    for bound in form:
        kind = _kind(bound)
        value = bound.value()
        choices = [
            {"value": str(key), "label": str(label)}
            for key, label in (getattr(bound.field, "choices", None) or [])
            if not isinstance(label, (list, tuple))
        ]
        many = [str(v) for v in (value or [])] if kind == "checks" else []
        if kind == "checkbox":
            shown = "on" if value and value not in ("false", "False", "0") else ""
        elif kind in ("checks", "file", "password"):
            shown = ""
        else:
            shown = _text(value)
        fields.append(
            {
                "name": bound.name,
                "label": str(bound.label),
                "kind": kind,
                "required": bool(bound.field.required),
                "help": str(bound.help_text or ""),
                "choices": choices,
                "value": shown,
                "values": many,
                "errors": [str(e) for e in bound.errors],
                "max_length": getattr(bound.field, "max_length", None),
            }
        )
    return {"fields": fields, "errors": [str(e) for e in form.non_field_errors()] if form.is_bound else []}


def post(values: dict) -> QueryDict:
    """What the app sent ({name: text | [texts] | true/false}) as a form reads it: lists as several values of one
    name, a box that is not ticked not at all."""
    data = QueryDict(mutable=True)
    for name, value in (values or {}).items():
        if isinstance(value, (list, tuple)):
            data.setlist(str(name), [str(v) for v in value])
        elif value is True:
            data[str(name)] = "on"
        elif value is False or value is None:
            continue
        else:
            data[str(name)] = str(value)
    return data
