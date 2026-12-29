from django.urls import path

from . import views

app_name = "selfcare"
urlpatterns = [
    path("checkups/", views.checkups, name="checkups"),
    path("checkups/calendar/", views.checkup_calendar, name="checkup_calendar"),
    path("blood-pressure/", views.pressure, name="pressure"),
    path("men/", views.men, name="men"),
    path("sleep-diary/", views.sleep, name="sleep"),
]
