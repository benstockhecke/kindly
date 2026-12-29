from django.urls import path

from . import care, message_views

app_name = "care"
urlpatterns = [
    path("", care.index, name="index"),
    path("waiting/", care.waiting, name="waiting"),
    path("packages/", care.packages, name="packages"),
    path("messages/", message_views.professional_list, name="messages"),
    path("messages/<int:pk>/", message_views.professional_thread, name="message_thread"),
    path("<int:pk>/", care.person, name="person"),
    path("<int:pk>/export.csv", care.export, name="export"),
    path("<int:pk>/document/<uuid:uid>/", care.document, name="document"),
    path("<int:pk>/end/", care.end_received, name="end"),
    path("<int:pk>/plan/", care.suggest_plan, name="suggest_plan"),
    path("<int:pk>/task/", care.suggest_task, name="suggest_task"),
    path("<int:pk>/act/", care.act, name="act"),
    path("<int:pk>/focus/", care.focus_request, name="focus"),
    path("<int:pk>/focus/withdraw/", care.focus_withdraw, name="focus_withdraw"),
]
