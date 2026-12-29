from ..modules import SourceModule


class LibreViewSourceConfig(SourceModule):
    name = "sources.libreview"
    label = "sources_libreview"
    verbose_name = "LibreView"
    default = True
    adapter_class = "source.LibreViewSource"
