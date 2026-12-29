from ..modules import SourceModule


class ClickUpSourceConfig(SourceModule):
    name = "sources.clickup"
    label = "sources_clickup"
    verbose_name = "ClickUp"
    default = True
    adapter_class = "adapter.ClickUpAdapter"
