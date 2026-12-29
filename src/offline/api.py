"""
Offline use for the app (ADR-0163; frontend/src/app/offline/, frontend/src/features/offline): the devices of the
person, the check a device makes at each start, and the CSRF value an offline session needs before it sends what
waited. The server never sees a key of the device.
"""

from __future__ import annotations

from uuid import UUID

from django.utils import formats, timezone
from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, outcome

router = Router(tags=["offline"])


def _person(request) -> int:
    from .service import person_may

    if not person_may(request.user):
        raise HttpError(404, "offline use is for a person's own area")
    return request.user.subject_id


class DeviceIn(Schema):
    device: UUID
    label: str = ""


class DeviceState(Schema):
    state: str  # "ok", "removed" (delete everything), "unknown" (not set up for this account)


@router.post("/devices", response=DeviceState, operation_id="offline_device_add")
def add(request, data: DeviceIn):
    from . import service

    found = service.register(_person(request), data.device, data.label)
    return {"state": "ok" if found else "removed"}


@router.get("/devices/{device}", response=DeviceState, operation_id="offline_device_check")
def check(request, device: UUID):
    from . import service

    return {"state": service.check(_person(request), device)}


class DeviceRow(Schema):
    device: UUID
    label: str
    created: str
    seen: str


@router.get("/devices", response=list[DeviceRow], operation_id="offline_devices")
def devices(request):
    from . import service

    def when(moment):
        return formats.date_format(timezone.localtime(moment), "SHORT_DATETIME_FORMAT")

    return [
        {"device": d.device, "label": d.label, "created": when(d.created_at), "seen": when(d.seen_at)}
        for d in service.listed(_person(request))
    ]


@router.delete("/devices/{device}", response=Outcome, operation_id="offline_device_remove")
def remove(request, device: UUID):
    from django.contrib import messages
    from django.utils.translation import gettext as _

    from . import service

    if not service.remove(_person(request), device):
        raise HttpError(404, "not a device of yours")
    messages.success(request, _("Removed. The device deletes its offline copy at its next connection."))
    return outcome(request)


class Csrf(Schema):
    csrf: str


@router.get("/csrf", response=Csrf, operation_id="offline_csrf")
def csrf(request):
    """The CSRF value for a page that came from the device, not from the server (the offline shell)."""
    from django.middleware.csrf import get_token

    _person(request)
    return {"csrf": get_token(request)}
