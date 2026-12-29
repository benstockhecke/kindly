from django.urls import path

from . import views

app_name = "notices"
urlpatterns = [path("<int:pk>/close/", views.dismiss, name="dismiss")]
