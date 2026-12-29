"""Outlook calendar through Microsoft Graph: kindly's entries into a calendar of the person's choice, by default
one of its own (ADR-0140, ADR-0170); on request also reading the person's appointments."""

from django.conf import settings
from django.utils.translation import gettext_lazy as _

from ..adapters import Capabilities, DataType
from ..calendar_write import READ_BACK, MicrosoftWriter
from ..write_settings import REMINDERS, Field, prefix_field


def _calendars(conn) -> list[tuple[str, str]]:
    """Where kindly may write: its own calendar, or one of the person's (listed by the worker at each compare)."""
    from django.utils.translation import gettext

    own = [("", gettext("%(brand)s (a calendar of its own)") % {"brand": settings.KINDLY_BRAND_NAME})]
    listed = (conn.options or {}).get("calendars") or []
    return own + [(str(c[0]), str(c[1])) for c in listed if isinstance(c, list | tuple) and len(c) == 2]


def _readable(conn) -> list[tuple[str, str]]:
    """The calendars kindly can read there, own and shared ones (listed by the worker at each compare)."""
    listed = (conn.options or {}).get("readable") or []
    return [(str(c[0]), str(c[1])) for c in listed if isinstance(c, list | tuple) and len(c) >= 2]


class MicrosoftWriterAdapter(MicrosoftWriter):
    source = "outlook_write"
    label = _("Outlook Calendar (Microsoft account)")
    short_label = _("Outlook Calendar")
    summary = _("Calendar through your Microsoft account: your entries there, your appointments on request")
    offered_by = "outlook"  # chosen on the page of the Outlook calendar, listed once connected
    data_types = {
        "events": DataType(
            "events",
            _("Appointments"),
            Capabilities(full_list=True),
            domains=("stress",),
            description=_(
                "Your appointments with time, title and location (no description, no participants), "
                "for hints on stress and time management."
            ),
            listed_back=READ_BACK,
            opt_in=True,
        ),
    }
    write_fields = (
        Field(
            "calendar",
            _("Calendar"),
            choices=_calendars,
            help=_("The list of your calendars is updated at each compare."),
        ),
        prefix_field(),
        Field("reminder", _("Reminder"), choices=REMINDERS),
        Field(
            "show_as",
            _("Show as"),
            choices=(("busy", _("Busy")), ("free", _("Free")), ("tentative", _("Tentative"))),
            default="busy",
        ),
        Field(
            "read",
            _("Also read my appointments from Outlook"),
            "check",
            default=False,
            help=_("For the assistant, free times, hints on busy days and the calendar widget."),
        ),
        Field(
            "read_calendars",
            _("Read these calendars"),
            "multi",
            choices=_readable,
            default=[],
            help=_("None ticked: your main calendar and the calendar above. The list is updated at each compare."),
        ),
        Field(
            "plan_calendars",
            _("Calendars for orientation only"),
            "multi",
            choices=_readable,
            default=[],
            help=_(
                'For a plan or template, e.g. "Planung": its appointments are shown and guide, but never count as '
                "busy time: not for free times, how full a day is or the veto of %(brand)s."
            ),
        ),
        Field(
            "shared_calendars",
            _("Calendars shared with others"),
            "multi",
            choices=_readable,
            default=[],
            help=_(
                "E.g. a family calendar: appointments there that do not concern you never count as your busy "
                "time. Which ones, say below."
            ),
        ),
        Field(
            "not_busy_titles",
            _("There, never busy time: appointments whose title begins with"),
            "text",
            default="",
            help=_('Separated by commas, e.g. "Alex" for the appointments only Alex has. Always applies.'),
            extra={"words": True},
        ),
        Field(
            "shared_note",
            _("How you use these calendars"),
            "note",
            default="",
            help=_(
                'In your own words, e.g.: "Shared with my partner Alex. Appointments beginning with Alex concern '
                "only Alex; 'INFO -' are my notes for Alex, the real time is in my own calendar; the rest we do "
                'together." Your assistant assesses each new appointment there by this; you can correct it in '
                "the chat. Until it is assessed, an appointment counts."
            ),
        ),
    )

    def settings_saved(self, conn) -> None:
        """Reading is switched on or off with the setting; any change is written at the next compare."""
        from ..calendar_write import mark
        from ..write_settings import values

        opted = ["events"] if values(conn, self)["read"] else []
        conn.options = {**(conn.options or {}), "opted_in": opted}
        conn.save(update_fields=["options", "updated_at"])
        mark(conn.subject_id)
