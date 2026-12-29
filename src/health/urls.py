from django.urls import path
from django.utils.translation import gettext_lazy as _

from core import spa

from . import views

app_name = "health"
urlpatterns = [
    path("", spa.shell("values", _("My values")), name="index"),
    path("value/<str:code>/", views.concept_history, name="concept"),
    path("trainings/", spa.shell("training", _("Trainings")), name="trainings"),
    # ADR-0162: a page of the app (frontend/src/features/night); the data come from health/api.py
    path("nights/", spa.shell("night", _("Nights")), name="nights"),
    path("nights/<str:day>/", spa.shell("night", _("Course of the night")), name="night"),
    path("meals/", spa.shell("meals", _("Meals")), name="meals"),
    path("habits/", spa.shell("habits", _("Habits")), name="habits"),
    path("month/", spa.shell("month", _("Month"), width="full"), name="month"),
    path("feel/", views.training_feel, name="training_feel"),  # Zielgruppen Z4
    path("axes/", views.chart_axes, name="axes"),
    path("source-order/", spa.shell("source_order", _("Order of the sources")), name="source_order"),
    path("links/separate/", views.separate, name="separate"),
    path("links/join/", views.join, name="join"),
    path("links/settings/", spa.shell("linking", _("Linking")), name="linking"),
    path("own/", views.own, name="own"),
    path("entries/", spa.shell("entries", _("All entries")), name="entries"),
    path("own/<int:pk>/delete/", views.own_delete, name="own_delete"),
    path("lab/", spa.shell("lab", _("Laboratory values"), width="wide"), name="lab"),
    path("lab/new/", views.lab_new, name="lab_new"),
    path("lab/<int:pk>/", views.lab_edit, name="lab_edit"),
    path("lab/<int:pk>/delete/", views.lab_delete, name="lab_delete"),
]
