from django.urls import path

from . import views

app_name = "women"
urlpatterns = [
    path("", views.index, name="index"),
    path("menopause/", views.menopause_page, name="menopause"),
    path("calendar/", views.to_calendar, name="to_calendar"),
]
