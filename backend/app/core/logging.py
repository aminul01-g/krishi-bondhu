import logging
import sys

# ``structlog`` is an OPTIONAL dependency. When it is not installed (e.g. a
# minimal/offline environment), we transparently fall back to the stdlib
# ``logging`` module so every ``get_logger(name)`` caller keeps working with the
# same ``.info()/.warning()/.error()/.exception()`` interface.
try:
    import structlog
    _HAVE_STRUCTLOG = True
except ImportError:  # pragma: no cover - exercised only without structlog
    structlog = None
    _HAVE_STRUCTLOG = False

from typing import Any

def configure_logging():
    """
    Configures structured logging for the application.
    Uses JSON output for production and colorful console output for development.

    No-op when structlog is unavailable (stdlib logging handles output).
    """
    if not _HAVE_STRUCTLOG:
        return
    # Shared processors
    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    structlog.configure(
        processors=shared_processors + [
            structlog.dev.ConsoleRenderer() # Default to console for dev. In prod, this would be JSON renderer.
        ],
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        wrapper_class=structlog.BoundLogger,
        cache_logger_on_first_use=True,
    )

def get_logger(name: str):
    """Returns a logger for the given module name.

    Returns a structlog BoundLogger when structlog is installed, otherwise a
    stdlib :class:`logging.Logger` — both expose the same call surface used
    across the app (``.info/.warning/.error/.exception/.debug``).
    """
    if _HAVE_STRUCTLOG:
        return structlog.get_logger(name)
    return _StdlibCompatLogger(logging.getLogger(name))


class _StdlibCompatLogger:
    """Stdlib logger accepting structlog-style keyword context.

    Call sites across the app use structlog conventions
    (``logger.exception(..., code=exc.code, exc=str(exc))``). A bare stdlib
    logger raises ``TypeError`` on those kwargs — which, discovered in live
    browser simulation (mission six, B-02), crashed the very error handler
    that was trying to log a 500. This adapter folds extra kwargs into the
    message and maps ``exc``/``exc_info`` onto stdlib exc_info handling.
    """

    def __init__(self, logger: logging.Logger) -> None:
        self._logger = logger

    def bind(self, **_kwargs):
        return self

    def _emit(self, level: int, msg, args, kwargs, *, force_exc_info: bool = False) -> None:
        exc = kwargs.pop("exc", None)
        exc_info = kwargs.pop("exc_info", None)
        if isinstance(exc, BaseException):
            exc_info = (type(exc), exc, exc.__traceback__)
        elif force_exc_info and exc_info is None:
            exc_info = True
        if kwargs:
            msg = f"{msg} " + " ".join(f"{k}={v!r}" for k, v in kwargs.items())
        self._logger.log(level, msg, *args, exc_info=exc_info)

    def debug(self, msg, *args, **kwargs) -> None:
        self._emit(logging.DEBUG, msg, args, kwargs)

    def info(self, msg, *args, **kwargs) -> None:
        self._emit(logging.INFO, msg, args, kwargs)

    def warning(self, msg, *args, **kwargs) -> None:
        self._emit(logging.WARNING, msg, args, kwargs)

    def error(self, msg, *args, **kwargs) -> None:
        self._emit(logging.ERROR, msg, args, kwargs)

    def exception(self, msg, *args, **kwargs) -> None:
        self._emit(logging.ERROR, msg, args, kwargs, force_exc_info=True)

    def critical(self, msg, *args, **kwargs) -> None:
        self._emit(logging.CRITICAL, msg, args, kwargs)

# Initialize logging on module load
configure_logging()
