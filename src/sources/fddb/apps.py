from ..modules import SourceModule


class FddbSourceConfig(SourceModule):
    name = "sources.fddb"
    label = "sources_fddb"
    verbose_name = "fddb"
    default = True
    adapter_class = "adapter.FddbAdapter"
