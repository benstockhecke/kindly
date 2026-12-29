"""This app's section of the personal data export (ADR-0098, accounts.data): what the person reported
in the beta, with the page picture (test of 2026-12-07, DB-01). The internal note of the administration
is not the person's data and stays out."""

from __future__ import annotations

import base64

from core.contributions import export_account


def reports(user) -> list:
    from .models import Feedback

    return [
        {
            "text": f.text,
            "page": f.path,
            "window": f.viewport,
            "browser": f.user_agent,
            "version": f.version,
            "simple_view": f.simple,
            "kind": f.kind,
            "status": f.status,
            "created_at": f.created_at,
            "page_picture_png": base64.b64encode(bytes(f.snapshot)).decode() if f.snapshot else None,
        }
        for f in Feedback.objects.filter(user=user).order_by("created_at")
    ]


def register() -> None:
    export_account.add("beta_reports", reports, order=370)
