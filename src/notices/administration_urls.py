"""The administration's page "Operation" (ADR-0146), in the namespace "administration" (config/urls.py)."""

from django.urls import path

from . import administration as views

urlpatterns = [
    path("operations/", views.operations, name="operations"),
    path("operations/maintenance/", views.maintenance_change, name="maintenance_change"),
    path("operations/announcements/new/", views.announcement_edit, name="announcement_new"),
    path("operations/announcements/<int:pk>/", views.announcement_edit, name="announcement"),
    path("operations/announcements/<int:pk>/action/", views.announcement_action, name="announcement_action"),
]
