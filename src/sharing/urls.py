from django.urls import path

from . import message_views, views

app_name = "sharing"
urlpatterns = [
    path("", views.index, name="index"),
    path("new/", views.new, name="new"),
    path("new/link/", views.link_created, name="link_created"),
    path("<int:pk>/edit/", views.edit, name="edit"),
    path("<int:pk>/end/", views.revoke, name="revoke"),
    path("<int:pk>/request/", views.decide_request, name="request"),
    path("<int:pk>/focus/reset/", views.focus_reset, name="focus_reset"),
    path("note/", views.note, name="note"),
    path("messages/", message_views.person_list, name="messages"),
    path("messages/<int:pk>/", message_views.person_thread, name="message_thread"),
    path("messages/<int:pk>/switch/", message_views.person_switch, name="message_switch"),
    path("<int:pk>/team/", views.team, name="team"),
]
