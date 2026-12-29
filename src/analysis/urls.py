from django.urls import path

from . import views

app_name = "analysis"
urlpatterns = [
    path("advice/", views.advice_page, name="advice"),
    path("energy/", views.energy, name="energy"),
    path("energy/tab/", views.energy_tab, name="energy_tab"),
    path("", views.index, name="index"),
    path("new/<str:key>/", views.new, name="new"),
    path("run/<int:pk>/", views.run, name="run"),
    path("run/<int:pk>/delete/", views.delete, name="delete"),
    path("trends/", views.trends, name="trends"),
    path("trends/size/", views.trends_size, name="trends_size"),
    path("explore/", views.explore, name="explore"),
    path("tab/<int:pk>/", views.board, name="board"),
    path("tab/<int:pk>/rename/", views.board_rename, name="board_rename"),
    path("tab/<int:pk>/delete/", views.board_delete, name="board_delete"),
    path("tab/new/", views.board_new, name="board_new"),
    path("tab/add/", views.board_add_finding, name="board_add_finding"),
]
