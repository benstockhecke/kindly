from ..modules import SourceModule


class ResMedSourceConfig(SourceModule):
    name = "sources.resmed"
    label = "sources_resmed"
    verbose_name = "ResMed"
    default = True
    adapter_class = "source.ResMedSource"
