from django.urls import path

from . import views

app_name = "visit"
urlpatterns = [
    path("report/", views.report, name="report"),
    path("emergency/", views.emergency, name="emergency"),
]
