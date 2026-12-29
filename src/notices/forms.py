from __future__ import annotations

from django import forms
from django.utils.translation import gettext_lazy as _

from accounts.models import PersonGroup

from .models import Announcement

LOCAL = "%Y-%m-%dT%H:%M"


def _when(**attrs):
    return forms.DateTimeInput(attrs={"type": "datetime-local", **attrs}, format=LOCAL)


class AnnouncementForm(forms.ModelForm):
    again = forms.BooleanField(label=_("Show it again to everybody who closed it"), required=False)

    class Meta:
        model = Announcement
        fields = [
            "title",
            "text",
            "kind",
            "display",
            "starts_at",
            "ends_at",
            "audience",
            "groups",
            "public",
            "dismissible",
        ]
        widgets = {
            "text": forms.Textarea(attrs={"rows": 4}),
            "starts_at": _when(),
            "ends_at": _when(),
            "groups": forms.CheckboxSelectMultiple,
            "kind": forms.RadioSelect,
            "display": forms.RadioSelect,
            "audience": forms.RadioSelect,
        }
        help_texts = {
            "ends_at": _("Empty: until you end it."),
            "public": _("Before signing in, for everybody; e.g. a maintenance ahead."),
            "dismissible": _("Off: the strip stays until the end. A window can always be closed."),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["starts_at"].input_formats = [LOCAL]
        self.fields["ends_at"].input_formats = [LOCAL]
        self.fields["groups"].queryset = PersonGroup.objects.order_by("name")
        self.fields["groups"].label_from_instance = lambda group: group.name
        if self.instance.pk is None:
            del self.fields["again"]

    def clean(self):
        data = super().clean()
        if data.get("audience") == Announcement.GROUPS and not data.get("groups"):
            self.add_error("groups", _("Choose at least one group."))
        if data.get("audience") != Announcement.GROUPS:
            data["groups"] = PersonGroup.objects.none()
        if data.get("public") and data.get("audience") != Announcement.ALL:
            self.add_error("public", _("Before signing in only an announcement for everybody can be shown."))
        if data.get("display") == Announcement.WINDOW:
            data["dismissible"] = True
        start, end = data.get("starts_at"), data.get("ends_at")
        if start and end and end <= start:
            self.add_error("ends_at", _("The end has to come after the start."))
        return data


class MaintenanceForm(forms.Form):
    message = forms.CharField(
        label=_("Text on the maintenance page"),
        required=False,
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text=_("Empty: a short standard text."),
    )
    until = forms.DateTimeField(label=_("Expected back"), required=False, input_formats=[LOCAL], widget=_when())
