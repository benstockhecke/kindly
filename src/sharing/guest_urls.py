from django.urls import path

from . import care

app_name = "guest"
urlpatterns = [
    path("<str:token>/", care.enter, name="enter"),
    path("<str:token>/view/", care.guest_view, name="view"),
    path("<str:token>/export.csv", care.guest_export, name="export"),
]
