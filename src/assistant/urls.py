from django.urls import path

from . import views

app_name = "assistant"
urlpatterns = [
    path("", views.settings_page, name="settings"),
    path("state/", views.state, name="state"),
    path("send/", views.send, name="send"),
    path("message/<uuid:uid>/", views.message, name="message"),
    path("message/<uuid:uid>/photo/<int:number>/", views.picture, name="picture"),
    path("stop/", views.stop, name="stop"),
    path("message/<uuid:uid>/confirm/", views.confirm, name="confirm"),
    path("message/<uuid:uid>/decline/", views.decline, name="decline"),
    path("nudge/", views.nudge, name="nudge"),
    path("seen/", views.seen, name="seen"),
]
