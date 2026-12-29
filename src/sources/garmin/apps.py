from ..modules import SourceModule


class GarminSourceConfig(SourceModule):
    name = "sources.garmin"
    label = "sources_garmin"
    verbose_name = "Garmin"
    default = True
    adapter_class = "adapter.GarminAdapter"
