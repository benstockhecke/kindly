from ..modules import SourceModule


class GoogleCalendarWriteConfig(SourceModule):
    name = "sources.gcal_write"
    label = "sources_gcal_write"
    verbose_name = "Google Kalender (schreiben)"
    default = True
    adapter_class = "adapter.GoogleWriterAdapter"
