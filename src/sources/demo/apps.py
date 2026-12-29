from ..modules import SourceModule


class DemoSourceConfig(SourceModule):
    name = "sources.demo"
    label = "sources_demo"
    verbose_name = "Demo source"
    default = True
    adapter_class = "adapter.DemoAdapter"
