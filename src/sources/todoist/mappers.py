"""Tasks in the common model: shared with the other task services (sources/tasks_mappers.py)."""

from ..shared.task_mappers import register

register("todoist", "projects")
