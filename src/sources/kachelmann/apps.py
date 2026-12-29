from ..modules import SourceModule


class KachelmannSourceConfig(SourceModule):
    name = "sources.kachelmann"
    label = "sources_kachelmann"
    verbose_name = "Kachelmannwetter"
    default = True
    adapter_class = "adapter.KachelmannAdapter"
