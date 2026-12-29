from django.urls import path

from . import views

app_name = "consumption"
urlpatterns = [
    path("alcohol/", views.alcohol, name="alcohol"),
    path("smokefree/", views.smokefree, name="smokefree"),
]
