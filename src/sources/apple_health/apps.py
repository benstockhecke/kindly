from ..modules import SourceModule


class AppleHealthSourceConfig(SourceModule):
    name = "sources.apple_health"
    label = "sources_apple_health"
    verbose_name = "Apple Health"
    default = True
    adapter_class = "source.AppleHealthSource"
