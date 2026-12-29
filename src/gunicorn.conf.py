"""Read by gunicorn from its working directory (/app/src), next to the options of the command line."""

from gunicorn.glogging import Logger

from config.logformat import mask


class MaskedLogger(Logger):
    """The access log without addresses that are keys by themselves (config.logformat.mask)."""

    def atoms(self, resp, req, environ, request_time):
        found = super().atoms(resp, req, environ, request_time)
        for name in ("U", "r", "f"):
            found[name] = mask(str(found.get(name) or "-"))
        return found


logger_class = MaskedLogger
