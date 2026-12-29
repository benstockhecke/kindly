"""
Limits for what a file can cost (test of 2026-12-07, S-DH1, U-1 to U-4). Synthetic files only.
"""

import io
import zipfile
from datetime import datetime

import pytest
from django.test import Client

from sources import edf
from sources.adapters import InvalidResponse
from sources.files import Archive
from synthetic_resmed import write_edf

SIGNAL = {"label": "MaskOn", "phys": (0, 1440), "dig": (0, 1440), "samples": 1}


def test_an_edf_header_cannot_claim_more_records_than_the_file_holds():
    """U-1: 512 bytes claiming 99,999,999 records kept the worker busy for hours."""
    data = write_edf(datetime(2026, 1, 1), [SIGNAL], [], record_duration=60, records_field=99_999_999)
    with pytest.raises(edf.EdfError):
        edf.EdfFile(data)
    empty = write_edf(datetime(2026, 1, 1), [{**SIGNAL, "samples": 0}], [], record_duration=60, records_field=5)
    with pytest.raises(edf.EdfError):
        edf.EdfFile(empty)


def test_a_day_summary_without_dates_or_with_too_many_days_is_refused():
    from zoneinfo import ZoneInfo

    from sources.resmed.source import ResMedSource

    data = write_edf(datetime(2026, 1, 1), [SIGNAL], [[[1]]] * 3, record_duration=86400)
    with pytest.raises(InvalidResponse):
        ResMedSource()._daily(data, ZoneInfo("Europe/Berlin"), set())


def _zip(members: int, size: int) -> io.BytesIO:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for i in range(members):
            z.writestr(f"DATALOG/{i}.edf", b"\x00" * size)
    out.seek(0)
    return out


def test_many_small_members_of_zeros_are_refused():
    """U-2: members just under 1 MiB passed the ratio check."""
    archive = Archive(_zip(3, 1024 * 1024 - 1))
    with pytest.raises(InvalidResponse):
        archive.read(archive.paths[0])


def test_a_huge_page_is_rendered_at_most_with_25_megapixels():
    """U-3: a PDF page of 200 x 200 inches."""
    from documents.labread import MAX_PAGE_PIXELS, render_scale

    scale = render_scale(14400, 14400)
    assert (14400 * scale) ** 2 <= MAX_PAGE_PIXELS * 1.01
    assert render_scale(595, 842) == pytest.approx(200 / 72)  # A4 stays at 200 dpi


def test_an_image_above_60_megapixels_is_refused():
    """U-4: Pillow itself refuses only from 120."""
    from PIL import Image

    from documents import store

    out = io.BytesIO()
    Image.new("1", (8500, 8500)).save(out, "PNG")
    with pytest.raises(store.Refused):
        store.cleaned(out.getvalue())


@pytest.mark.django_db
def test_a_request_larger_than_kindly_takes_is_refused_before_it_is_read():
    """S-DH1: 200 MB to the sign-in page without an account."""
    response = Client().post(
        "/accounts/login/", data=b"x", content_type="application/octet-stream", CONTENT_LENGTH=str(200 * 1024 * 1024)
    )
    assert response.status_code == 413


def test_lines_the_lab_reader_does_not_know_are_named():
    """UXP-15: values were dropped silently."""
    from types import SimpleNamespace

    from documents.labread import parse

    hb = SimpleNamespace(
        name_de="Hämoglobin",
        name_en="Haemoglobin",
        unit="g/dl",
        alt_units=[],
        to_canonical=lambda v, u: v,
        plausible=lambda v: True,
    )
    found = parse("Hämoglobin 14,1 g/dl 12,0 - 16,0\nEstradiol 85 pg/ml\nFSH 7,2 IU/l", {"loinc:718-7": hb})
    assert [i["code"] for i in found["items"]] == ["loinc:718-7"]
    assert found["skipped"] == ["Estradiol", "FSH"]
