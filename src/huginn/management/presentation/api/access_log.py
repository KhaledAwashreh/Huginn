"""Keep OAuth authorization codes out of Uvicorn access logs."""

from logging import Filter, LogRecord, getLogger

from huginn.management.security.google_flow import GOOGLE_CALLBACK_PATH


class _GoogleCallbackFilter(Filter):
    def filter(self, record: LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path, _, _ = args[2].partition("?")
            if path == GOOGLE_CALLBACK_PATH:
                record.args = (*args[:2], path, *args[3:])
        return True


_google_filter = _GoogleCallbackFilter()


def redact_google_callback_access_log() -> None:
    getLogger("uvicorn.access").addFilter(_google_filter)
