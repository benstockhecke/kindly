from ..modules import SourceModule


class YazioSourceConfig(SourceModule):
    name = "sources.yazio"
    label = "sources_yazio"
    verbose_name = "YAZIO"
    default = True
    adapter_class = "adapter.YazioAdapter"
