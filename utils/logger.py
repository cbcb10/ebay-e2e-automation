"""Central logging setup.

Responsible for:
    Configuring ONE project logger (console + ``logs/run.log``) exactly once,
    and handing out named child loggers via ``get_logger``.

Must NOT:
    Know about eBay, pages, flows or Allure.

Uses layers:
    None inside the project (standard library ``logging`` only).
"""
from __future__ import annotations

import logging
from pathlib import Path

ROOT_LOGGER_NAME: str = "ebay"
LOG_FORMAT: str = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
DEFAULT_LOG_DIR: Path = Path("logs")
LOG_FILE_NAME: str = "run.log"


def configure_logging(log_dir: Path = DEFAULT_LOG_DIR, level: int = logging.INFO) -> None:
    """Attach console and file handlers to the project root logger (idempotent)."""
    raise NotImplementedError


def get_logger(name: str) -> logging.Logger:
    """Return a child logger of the project root logger."""
    raise NotImplementedError
