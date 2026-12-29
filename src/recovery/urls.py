from django.urls import path

from . import views

app_name = "recovery"
urlpatterns = [path("", views.index, name="index"), path("plan/", views.plan_page, name="plan")]
