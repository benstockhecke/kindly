from django.urls import path

from . import views

app_name = "focus"
urlpatterns = [path("", views.index, name="index")]
