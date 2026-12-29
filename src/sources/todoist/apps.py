from ..modules import SourceModule


class TodoistSourceConfig(SourceModule):
    name = "sources.todoist"
    label = "sources_todoist"
    verbose_name = "Todoist"
    default = True
    adapter_class = "adapter.TodoistAdapter"
