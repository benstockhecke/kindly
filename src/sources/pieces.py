"""
Uploads in pieces (ADR-0160): a memory card of a CPAP device or an Apple Health export has a gigabyte or more, and
over a slow line that takes longer than any single request may (gunicorn ends a request after 15 minutes). The
page's script sends the file in pieces of 8 MiB instead:

* ``start``: size and time zone; the upload is created ("being uploaded"), checked against the source's limit and the
  person's space. Asks for a fresh sign-in like the upload form;
* ``piece``: one piece as the request body, stored at once as a blob of its own, encrypted with a key of its own (the
  web process holds a key only for one request and cannot unwrap it later); sending a piece again replaces it;
* ``state``: which pieces arrived, so a broken upload goes on where it stopped, also after reloading the page;
* ``finish``: all pieces there and together the announced size: the upload waits for the worker, which reads the
  pieces one after the other as one file (``files.PiecesReader``).

An upload that gets no piece for two days is removed (``files.stale_uploads``).
"""

from __future__ import annotations

import math

from django.http import Http404, JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from core.rls import ensure_subject

from .adapters import FileSource
from .files import QUOTA_BYTES, BlobWriter, used_bytes
from .models import Blob, FileUpload, SourceConnection

PIECE_BYTES = 8 * 1024 * 1024
READ_BYTES = 256 * 1024


def _adapter(source):
    from .views import adapter_or_404

    adapter = adapter_or_404(source)
    if not isinstance(adapter, FileSource):
        raise Http404
    return adapter


def _signed_in(request):
    if not request.user.is_authenticated:
        raise Http404


def _upload(source, pk) -> FileUpload:
    """The person's own upload of this source that is still arriving (the database's rules see to the person)."""
    found = FileUpload.objects.filter(pk=pk, connection__source=source, status=FileUpload.Status.RECEIVING).first()
    if found is None:
        raise Http404
    return found


def pieces_of(size: int) -> int:
    return max(1, math.ceil(size / PIECE_BYTES))


def _state(upload) -> dict:
    received = sorted(Blob.objects.filter(upload=upload, complete=True).values_list("piece", flat=True))
    return {"id": upload.pk, "piece_bytes": PIECE_BYTES, "pieces": pieces_of(upload.size), "received": received}


def _error(text, status=400):
    return JsonResponse({"error": str(text)}, status=status)


@require_POST
def start(request, source):
    from django.utils.translation import gettext as _

    from core import reauth

    from .views import UploadForm, connection_or_none

    _signed_in(request)
    reauth.raise_if_reauthentication_required(request)  # like the upload form: the page signs in again
    adapter = _adapter(source)
    try:
        size = int(request.POST.get("size") or 0)
    except ValueError:
        size = 0
    if size <= 0:
        return _error(_("Please choose a file."))
    if size > adapter.max_upload_bytes:
        return _error(_("The file is too large."))
    if used_bytes(request.user.subject_id) + size > QUOTA_BYTES:  # U-2
        return _error(_("Your space for original files is full (20 GB). Please ask the administration."))
    conn = connection_or_none(source)
    from .models import SourceDevice

    devices = list(SourceDevice.objects.filter(connection=conn)) if conn else []
    form = UploadForm(request.POST, devices=devices)
    if not form.is_valid():
        return _error(" ".join(str(e) for errors in form.errors.values() for e in errors))
    subject_id = request.user.subject_id
    ensure_subject(subject_id)
    if conn is None:
        conn = SourceConnection.objects.create(
            subject_id=subject_id, source=source, status=SourceConnection.Status.ACTIVE, initial_depth_days=0
        )
    upload = FileUpload.objects.create(
        subject_id=subject_id,
        connection=conn,
        size=size,
        device_tz=form.cleaned_data["device_tz"],
        device_hint=form.cleaned_data.get("device_hint") or "",
    )
    return JsonResponse(_state(upload))


@require_GET
def known(request, source):
    """The files of this source kindly holds already: {path: [size, sha256]}, so the page sends only what is new or
    changed (request, 2026-12-13: "nur das hochlädt, was nicht schon vorhanden ist, bzw. was korrupt übertragen wurde").
    The person's own list; nothing about anyone else."""
    from .models import RawFile

    _signed_in(request)
    _adapter(source)
    ensure_subject(request.user.subject_id)
    rows = RawFile.objects.filter(subject_id=request.user.subject_id, source=source).values_list(
        "path", "size", "sha256"
    )
    return JsonResponse({"files": {path: [size, digest] for path, size, digest in rows}})


@require_GET
def state(request, source, pk):
    _signed_in(request)
    _adapter(source)
    return JsonResponse(_state(_upload(source, pk)))


@require_POST
def piece(request, source, pk, number):
    """One piece as the raw body (application/octet-stream), read in steps and encrypted as it arrives."""
    from django.utils.translation import gettext as _

    _signed_in(request)
    _adapter(source)
    upload = _upload(source, pk)
    count = pieces_of(upload.size)
    if number >= count:
        return _error(_("This piece does not belong to the file."))
    expected = PIECE_BYTES if number < count - 1 else upload.size - PIECE_BYTES * (count - 1)
    writer = BlobWriter(upload.subject_id)
    got = 0
    while True:
        data = request.read(READ_BYTES)
        if not data:
            break
        got += len(data)
        if got > expected:
            break
        writer.write(data)
    blob = writer.close()
    if got != expected:
        blob.delete()
        return _error(_("The piece arrived incomplete; it is sent again."), status=409)
    old = Blob.objects.filter(upload=upload, piece=number).exclude(pk=blob.pk)
    old.delete()  # sent again: the new one counts
    Blob.objects.filter(pk=blob.pk).update(upload=upload, piece=number)
    FileUpload.objects.filter(pk=upload.pk).update(last_piece_at=timezone.now())
    return JsonResponse({"piece": number, "received": got})


@require_POST
def finish(request, source, pk):
    from django.utils.translation import gettext as _

    _signed_in(request)
    adapter = _adapter(source)
    upload = _upload(source, pk)
    found = _state(upload)
    if found["received"] != list(range(found["pieces"])):
        return _error(_("Not all pieces have arrived yet."), status=409)
    total = sum(Blob.objects.filter(upload=upload).values_list("size", flat=True))
    if total != upload.size:
        return _error(_("The file arrived with another size; please upload it again."), status=409)
    upload.status = FileUpload.Status.UPLOADED
    upload.save(update_fields=["status"])
    from django.contrib import messages
    from django.urls import reverse

    messages.success(request, _("The file has been received. It is being imported now."))
    return JsonResponse({"done": True, "next": reverse("sources:detail", args=[adapter.source])})


@require_POST
def drop(request, source, pk):
    """The person cancels: the pieces go at once."""
    _signed_in(request)
    upload = _upload(source, pk)
    upload.delete()  # the pieces go with it (DB_CASCADE)
    return JsonResponse({"dropped": True, "at": timezone.now().isoformat()})
