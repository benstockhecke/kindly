from ..modules import SourceModule


class PolarSourceConfig(SourceModule):
    name = "sources.polar"
    label = "sources_polar"
    verbose_name = "Polar"
    default = True
    adapter_class = "adapter.PolarAdapter"
