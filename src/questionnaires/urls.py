from django.urls import path

from . import views

app_name = "questionnaires"
urlpatterns = [
    path("", views.index, name="index"),
    path("<slug:key>/", views.fill, name="fill"),
    path("<slug:key>/result/", views.result, name="result"),
]
