from ..modules import SourceModule


class HabitifySourceConfig(SourceModule):
    name = "sources.habitify"
    label = "sources_habitify"
    verbose_name = "Habitify"
    default = True
    adapter_class = "adapter.HabitifyAdapter"
