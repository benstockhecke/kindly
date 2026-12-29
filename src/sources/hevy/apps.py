from ..modules import SourceModule


class HevySourceConfig(SourceModule):
    name = "sources.hevy"
    label = "sources_hevy"
    verbose_name = "Hevy"
    default = True
    adapter_class = "adapter.HevyAdapter"
