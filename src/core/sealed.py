"""
Free text that names people or says something about health, encrypted in
the data database (DA-14, ADR-0116): titles of documents, notes on
contacts, names of tabs and periods of the analysis, the "for whom" of a
share, names of own skills.

``SealedTextField`` keeps the box of core.notes (``{"kid", "nonce", "ct"}``)
in a JSON column; the attribute reads and writes plain text:

    document.title = "Arztbrief"     # plain text in memory
    document.save()                  # the database gets the box
    document.title                   # "Arztbrief" again

The box is bound to the person (``subject_id``) and to the table and column,
so it does not open in another person's row or another column. Text stored
before this field existed (a JSON string) still reads as plain text and is
sealed by the worker job ``core.seal`` (or at its next save).

Not for filtering or ordering in the database: the database sees only the
box. ``.values()`` returns the box; use ``plain()`` for it.
"""

from __future__ import annotations

from django.db import models

from . import notes


def _ref(model, name: str) -> str:
    return f"sealed:{model._meta.db_table}.{name}"


def plain(value, *, subject_id, model, name: str) -> str:
    """Plain text of a stored value (a box, an old plain string or nothing)."""
    if notes.is_box(value):
        try:
            return notes.decrypt(value, subject_id=subject_id, ref=_ref(model, name)).get("text", "")
        except Exception:  # noqa: BLE001 - a lost key must not break a page; the export marks it (DB-04)
            return ""
    return value if isinstance(value, str) else ""


def for_export(value, *, subject_id, model, name: str):
    """For the person's own export: the text, or {"unreadable": true} if the box cannot be opened."""
    if notes.is_box(value):
        found = notes.for_export(value, subject_id=subject_id, ref=_ref(model, name))
        return found.get("text", "") if "text" in found else found
    return value if isinstance(value, str) else ""


class _Plain:
    """The attribute: plain text for the code, the box for the database."""

    def __init__(self, field):
        self.field = field

    def __get__(self, instance, owner=None):
        if instance is None:
            return self
        value = instance.__dict__.get(self.field.attname, "")
        return plain(value, subject_id=instance.subject_id, model=type(instance), name=self.field.name)

    def __set__(self, instance, value):
        instance.__dict__[self.field.attname] = value


class SealedTextField(models.JSONField):
    def __init__(self, *args, max_length: int | None = None, **kwargs):
        self.text_length = max_length
        kwargs.setdefault("default", str)  # a callable: "" for each new row
        kwargs.setdefault("blank", True)
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        if self.text_length is not None:
            kwargs["max_length"] = self.text_length
        return name, path, args, kwargs

    def formfield(self, **kwargs):
        """A text box in forms, not a JSON field: forms see the plain text."""
        from django import forms

        return forms.CharField(
            label=self.verbose_name,
            max_length=self.text_length,
            required=not self.blank,
            help_text=self.help_text,
            **{k: v for k, v in kwargs.items() if k in ("widget", "initial")},
        )

    def contribute_to_class(self, cls, name, *args, **kwargs):
        super().contribute_to_class(cls, name, *args, **kwargs)
        setattr(cls, self.name, _Plain(self))

    def pre_save(self, model_instance, add):
        value = model_instance.__dict__.get(self.attname, "")
        if notes.is_box(value):
            return value
        text = (value or "")[: self.text_length] if self.text_length else (value or "")
        if not text:
            return ""
        box = notes.encrypt(
            {"text": text}, subject_id=model_instance.subject_id, ref=_ref(type(model_instance), self.name)
        )
        model_instance.__dict__[self.attname] = box
        return box


def readable(queryset, *fields: str, sealed: tuple[str, ...]) -> list[dict]:
    """``queryset.values(*fields)`` with the sealed ones as plain text (for exports)."""
    rows = []
    for row in queryset.values("subject_id", *fields):
        subject_id = row.pop("subject_id")
        for name in sealed:
            row[name] = for_export(row[name], subject_id=subject_id, model=queryset.model, name=name)
        rows.append(row)
    return rows


def seal_subject(subject_id) -> bool:
    """Worker job ``core.seal``: seal what one person still has in plain text
    (written before 2026-12-08), table by table; apps with free text inside
    JSON add their own step (core.contributions.sealers)."""
    from django.apps import apps

    from .contributions import sealers
    from .rls import session_subject

    done = False
    with session_subject(subject_id):
        for model in apps.get_models():
            fields = [f for f in model._meta.concrete_fields if isinstance(f, SealedTextField)]
            if not fields:
                continue
            for row in model.objects.filter(subject_id=subject_id):
                plain_now = [
                    f.name for f in fields if isinstance(row.__dict__.get(f.attname), str) and row.__dict__[f.attname]
                ]
                if plain_now:
                    row.save(update_fields=plain_now)
                    done = True
        for step in sealers:
            done = bool(step(subject_id)) or done
    return done
