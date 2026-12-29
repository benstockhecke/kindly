from ..modules import SourceModule


class OutlookCalendarSourceConfig(SourceModule):
    name = "sources.outlook"
    label = "sources_outlook"
    verbose_name = "Outlook Kalender"
    default = True
    adapter_class = "adapter.OutlookCalendarAdapter"
