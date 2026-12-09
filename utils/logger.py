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
import sys
from pathlib import Path

ROOT_LOGGER_NAME: str = "ebay"
LOG_FORMAT: str = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
DEFAULT_LOG_DIR: Path = Path("logs")
LOG_FILE_NAME: str = "run.log"
LOG_FILE_ENCODING: str = "utf-8"


def configure_logging(log_dir: Path = DEFAULT_LOG_DIR, level: int = logging.INFO) -> None:
    """Attach console and file handlers to the project root logger (idempotent)."""
    root = logging.getLogger(ROOT_LOGGER_NAME)
    if root.handlers:
        return

    log_dir.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter(LOG_FORMAT)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    file_handler = logging.FileHandler(log_dir / LOG_FILE_NAME, encoding=LOG_FILE_ENCODING)
    file_handler.setFormatter(formatter)

    root.setLevel(level)
    root.addHandler(console_handler)
    root.addHandler(file_handler)


def get_logger(name: str) -> logging.Logger:
    """Return a child logger of the project root logger."""
    return logging.getLogger(f"{ROOT_LOGGER_NAME}.{name}")
