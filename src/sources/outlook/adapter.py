"""Outlook.com calendar by its published iCal address (ADR-0090; sources/ical.py)."""

from django.utils.translation import gettext_lazy as _

from ..ical import ICalAdapter


class OutlookCalendarAdapter(ICalAdapter):
    source = "outlook"
    label = _("Outlook Calendar")
    summary = _("Calendar: appointments for hints on stress and time management (read only)")
    hosts = ("outlook.live.com", "outlook.office365.com", "outlook.office.com")
    other_way = "outlook_write"  # the Microsoft account, offered on the connect page (ADR-0170)
    credential_fields = {
        "url": _(
            "ICS address of the published calendar (outlook.com in the browser: "
            "Settings, Calendar, Shared calendars, Publish a calendar)"
        )
    }
