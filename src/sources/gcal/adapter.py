"""Google Calendar by its secret iCal address (ADR-0090; sources/ical.py)."""

from django.utils.translation import gettext_lazy as _

from ..ical import ICalAdapter


class GoogleCalendarAdapter(ICalAdapter):
    source = "gcal"
    label = _("Google Calendar")
    summary = _("Calendar: appointments for hints on stress and time management (read only)")
    hosts = ("calendar.google.com",)
    credential_fields = {
        "url": _("Secret address in iCal format (Google Calendar: settings of the calendar, “Integrate calendar”)")
    }
