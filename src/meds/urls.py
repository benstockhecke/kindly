from django.urls import path

from . import views

app_name = "meds"
urlpatterns = [
    path("", views.index, name="index"),
    path("supplements/", views.supplements, name="supplements"),
    path("photo/<uuid:uid>/", views.package_photo, name="photo"),
]
