"""The page "Use offline" (ADR-0163) is a page of the app (frontend/src/features/offline); its data: offline/api.py."""

from django.utils.translation import gettext_lazy as _

from core import spa

setup = spa.shell("offline-setup", _("Use offline"))
