from ..modules import SourceModule


class OutlookCalendarWriteConfig(SourceModule):
    name = "sources.outlook_write"
    label = "sources_outlook_write"
    verbose_name = "Outlook Kalender (schreiben)"
    default = True
    adapter_class = "adapter.MicrosoftWriterAdapter"
