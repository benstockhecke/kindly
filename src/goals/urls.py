from django.urls import path

from . import views

app_name = "goals"
urlpatterns = [path("", views.index, name="index"), path("experiments/", views.experiments, name="experiments")]
