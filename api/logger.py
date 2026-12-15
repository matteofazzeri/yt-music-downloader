"""Logging configuration for LinkThatArtist."""

import logging
import logging.handlers
import os
from pathlib import Path

API_DIR = Path(__file__).resolve().parent
LOG_DIR = API_DIR.parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

LOG_FILE = LOG_DIR / "app.log"
MAX_BYTES = 5 * 1024 * 1024  # 5 MB
BACKUP_COUNT = 3

FORMAT = "[%(asctime)s] [%(levelname)s] [%(name)s] - %(message)s"
DATEFMT = "%Y-%m-%d %H:%M:%S"


def setup_logging(level=logging.INFO):
    """Configure root logger with console and rotating file handlers."""
    root = logging.getLogger()
    root.setLevel(level)

    # Clear any existing handlers
    root.handlers.clear()

    # Console handler
    console = logging.StreamHandler()
    console.setLevel(level)
    console.setFormatter(logging.Formatter(FORMAT, datefmt=DATEFMT))
    root.addHandler(console)

    # Rotating file handler
    file_handler = logging.handlers.RotatingFileHandler(
        LOG_FILE, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(logging.Formatter(FORMAT, datefmt=DATEFMT))
    root.addHandler(file_handler)

    # Reduce noise from third-party libraries
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("musicbrainzngs").setLevel(logging.WARNING)
    logging.getLogger("ytmusicapi").setLevel(logging.WARNING)
    logging.getLogger("yt_dlp").setLevel(logging.WARNING)

    return root


def get_logger(name):
    """Get a logger for a specific module."""
    return logging.getLogger(name)