"""
Static files with the release in their address (``/static/css/kindly.css?v=v0.6.2``):
the browser may then keep them for a year without asking again (Caddy sends
"immutable" for versioned addresses), and a new release gets new addresses.
Behind the relay to production every saved question is a round trip. In
development ("dev") the addresses stay plain and are asked for each time.
"""

from django.conf import settings
from django.contrib.staticfiles.storage import StaticFilesStorage


class VersionedStaticFilesStorage(StaticFilesStorage):
    def url(self, name):
        found = super().url(name)
        version = getattr(settings, "KINDLY_VERSION", "dev")
        if not version or version == "dev":
            return found
        return f"{found}{'&' if '?' in found else '?'}v={version}"
