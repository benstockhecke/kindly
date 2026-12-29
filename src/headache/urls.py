from django.urls import path

from . import views

app_name = "headache"
urlpatterns = [path("", views.index, name="index")]
