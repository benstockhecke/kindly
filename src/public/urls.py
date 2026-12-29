from django.urls import path

from . import views

app_name = "public"
urlpatterns = [
    path("fachleute/", views.professionals, name="professionals"),
    path("warteliste/", views.waitlist, name="waitlist"),
    path("warteliste/<str:token>/", views.waitlist_confirm, name="waitlist_confirm"),
    path("warteliste/<str:token>/austragen/", views.waitlist_leave, name="waitlist_leave"),
    path("<str:key>/", views.topic, name="topic"),
]
