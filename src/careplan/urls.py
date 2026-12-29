from django.urls import path

from . import views

app_name = "careplan"
urlpatterns = [path("", views.index, name="index")]
