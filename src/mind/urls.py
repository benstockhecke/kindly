from django.urls import path

from . import stress_views, views

app_name = "mind"
urlpatterns = [
    path("", views.overview, name="overview"),
    path("diary/", views.diary, name="diary"),
    path("diary/moment/", views.moment, name="moment"),
    path("diary/review/", views.day, name="review"),
    path("diary/entry/<str:key>/delete/", views.delete, name="delete"),
    path("diary/history/", views.calendar, name="history"),
    path("diary/day/<str:day>/", views.day_view, name="day"),
    path("diary/week/", views.week, name="week"),
    path("topics/", views.topics, name="topics"),
    path("tension/skills/", views.skills, name="skills"),
    path("tension/breathe/", views.breathe, name="breathe"),
    path("activation/activities/", views.activities, name="activities"),
    path("crisis/", views.crisis, name="crisis"),
    path("stress/", stress_views.stress, name="stress"),
    path("stress/exercises/", stress_views.calm, name="calm"),
    path("stress/exercises/<str:key>/", stress_views.exercise, name="calm_exercise"),
    path("early/", views.early_toggle, name="early_toggle"),
]
