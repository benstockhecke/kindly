"""Google Calendar, writing: kindly's entries into a calendar "kindly" of its own (ADR-0140)."""

from django.utils.translation import gettext_lazy as _

from ..calendar_write import GoogleWriter
from ..write_settings import prefix_field


class GoogleWriterAdapter(GoogleWriter):
    source = "gcal_write"
    label = _("Google Calendar (write)")
    short_label = _("Google Calendar")
    summary = _("Calendar: your entries from here in a calendar of their own at Google")
    write_fields = (prefix_field(),)

    def settings_saved(self, conn) -> None:
        """A new prefix: every entry is written again at the next compare."""
        from ..calendar_write import mark

        mark(conn.subject_id)
