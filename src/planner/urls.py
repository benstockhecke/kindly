from django.urls import path

from . import views

app_name = "planner"
urlpatterns = [
    path("", views.week, name="week"),
    path("<uuid:uid>.ics", views.ics, name="ics"),
]
