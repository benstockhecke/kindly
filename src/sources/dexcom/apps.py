from ..modules import SourceModule


class DexcomSourceConfig(SourceModule):
    name = "sources.dexcom"
    label = "sources_dexcom"
    verbose_name = "Dexcom"
    default = True
    adapter_class = "adapter.DexcomAdapter"
