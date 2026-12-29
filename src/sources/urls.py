from django.urls import path

from . import pieces, views

app_name = "sources"
urlpatterns = [
    path("", views.index, name="index"),
    path("<slug:source>/", views.detail, name="detail"),
    path("<slug:source>/connect/", views.connect, name="connect"),
    path("<slug:source>/connected/", views.oauth_return, name="oauth_return"),
    path("<slug:source>/upload/", views.upload, name="upload"),
    # ADR-0160: large files in pieces
    path("<slug:source>/upload/start/", pieces.start, name="upload_start"),
    path("<slug:source>/upload/known/", pieces.known, name="upload_known"),
    path("<slug:source>/upload/<int:pk>/", pieces.state, name="upload_state"),
    path("<slug:source>/upload/<int:pk>/piece/<int:number>/", pieces.piece, name="upload_piece"),
    path("<slug:source>/upload/<int:pk>/finish/", pieces.finish, name="upload_finish"),
    path("<slug:source>/upload/<int:pk>/drop/", pieces.drop, name="upload_drop"),
    path("<slug:source>/devices/add/", views.device_add, name="device_add"),
    path("<slug:source>/devices/<int:device_id>/remove/", views.device_remove, name="device_remove"),
    path("<slug:source>/disconnect/", views.disconnect, name="disconnect"),
    path("<slug:source>/place/", views.place, name="place"),
    path("<slug:source>/delete-data/", views.delete_data, name="delete_data"),
    path("<slug:source>/sync-now/", views.sync_now, name="sync_now"),
    path("<slug:source>/target/", views.task_target, name="task_target"),
    path("<slug:source>/data-types/", views.data_types, name="data_types"),
    path("<slug:source>/data-types/<slug:data_type>/delete/", views.delete_type_data, name="delete_type_data"),
]
