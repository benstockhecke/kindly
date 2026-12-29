from django.urls import path

from health import soreness

from . import views

app_name = "home"
urlpatterns = [
    path("save/", views.save, name="save"),
    path("add/", views.add, name="add"),
    path("widget/<str:wid>/settings/", views.settings, name="settings"),
    path("entry/", views.quick_entry, name="entry"),
    path("soreness/", soreness.save, name="soreness"),
]
