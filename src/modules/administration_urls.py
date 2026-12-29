"""The administration's pages of the catalogue (ADR-0143), in the namespace "administration" (config/urls.py)."""

from django.urls import path

from . import administration as views
from . import medical_admin

urlpatterns = [
    path("blocks/", views.blocks, name="blocks"),
    path("blocks/approval/", views.block_policy, name="block_policy"),
    path("blocks/requests/<int:pk>/", views.block_request, name="block_request"),
    path("blocks/<slug:kind>/<slug:key>/", views.block_detail, name="block"),
    path("blocks/<slug:kind>/<slug:key>/audience/", views.block_audience, name="block_audience"),
    path("blocks/<slug:kind>/<slug:key>/<slug:action>/", views.block_action, name="block_action"),
    path("medical/", medical_admin.medical_parts, name="medical"),
    path("medical/change/", medical_admin.medical_change, name="medical_change"),
    path("groups/", medical_admin.group_list, name="groups"),
    path("groups/new/", medical_admin.group_new, name="group_new"),
    path("groups/<int:pk>/", medical_admin.group_detail, name="group"),
    path("groups/<int:pk>/medical/", medical_admin.group_parts, name="group_parts"),
]
