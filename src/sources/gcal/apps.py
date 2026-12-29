from ..modules import SourceModule


class GoogleCalendarSourceConfig(SourceModule):
    name = "sources.gcal"
    label = "sources_gcal"
    verbose_name = "Google Kalender"
    default = True
    adapter_class = "adapter.GoogleCalendarAdapter"
