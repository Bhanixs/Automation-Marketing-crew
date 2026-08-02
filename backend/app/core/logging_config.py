"""
Structured logging setup.

Call ``configure_logging()`` once at application startup. Everywhere else, get a
named logger via ``get_logger(__name__)``. Logs are emitted as single-line
records with timestamp, level, logger name, and message, which is easy to read
in development and to ship to a log aggregator in production.
"""

from __future__ import annotations

import logging
import sys

from app.core.config import settings

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_configured = False


def configure_logging() -> None:
    """Configure the root logger. Idempotent — safe to call more than once."""
    global _configured
    if _configured:
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(fmt=_LOG_FORMAT, datefmt=_DATE_FORMAT))

    root = logging.getLogger()
    root.setLevel(settings.LOG_LEVEL)
    # Avoid duplicate handlers if a framework (e.g. uvicorn) already added some.
    root.handlers.clear()
    root.addHandler(handler)

    # Tame noisy third-party loggers in non-debug mode.
    if settings.LOG_LEVEL != "DEBUG":
        for noisy in ("httpx", "httpcore", "pymongo", "LiteLLM", "litellm"):
            logging.getLogger(noisy).setLevel(logging.WARNING)

    _configured = True


def get_logger(name: str) -> logging.Logger:
    """Return a logger; ensures logging is configured first."""
    if not _configured:
        configure_logging()
    return logging.getLogger(name)
