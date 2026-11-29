"""
logger.py — Centralized Logging Setup
======================================
Purpose:
    Every module in the project imports get_logger() from here.
    This ensures ALL logs — from scrapers, scoring, email, dashboard —
    go to the SAME log file with the SAME format.

Log Format Example:
    2026-11-15 09:00:01 | INFO     | scrape_node     | 🔍 Scraping RemoteOK...
    2026-11-15 09:00:03 | WARNING  | filter_node     | ⚠️  Duplicate skipped: abc123
    2026-11-15 09:00:07 | ERROR    | email_sender    | ❌ SMTP connection failed

Usage in any module:
    from logger import get_logger
    log = get_logger(__name__)
    log.info("Starting scraper...")
    log.error("Something went wrong: %s", str(e))
"""

import logging
import logging.handlers
from pathlib import Path


class SafeTimedRotatingFileHandler(logging.handlers.TimedRotatingFileHandler):
    """
    Windows-safe TimedRotatingFileHandler.
    Prevents WinError 32 (file lock by another process) during midnight rollover.
    """
    def doRollover(self):
        try:
            super().doRollover()
        except (PermissionError, OSError):
            # On Windows, if file is locked by another process/handle, continue writing to base file
            pass


def get_logger(name: str) -> logging.Logger:
    """
    Returns a configured Logger instance for the given module name.

    The logger writes to BOTH:
      1. The rotating daily log file (logs/app.log)
      2. The terminal (console) with coloured output

    Args:
        name (str): Usually __name__ from the calling module.
                    Gives each module its own named logger.

    Returns:
        logging.Logger: Configured logger instance.
    """
    # Import here to avoid circular import at module level
    from config import cfg

    # Ensure the logs directory exists
    cfg.LOG_DIR.mkdir(parents=True, exist_ok=True)

    # Get or create the logger for this module name
    logger = logging.getLogger(name)

    # Only add handlers ONCE — avoids duplicate log messages
    if logger.handlers:
        return logger

    # Set the minimum log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    level = getattr(logging, cfg.LOG_LEVEL.upper(), logging.INFO)
    logger.setLevel(level)

    # ── Log Format ──────────────────────────────────────────────────────────
    # %(asctime)s   → Timestamp (e.g. 2026-11-15 09:00:01)
    # %(levelname)  → Log level (INFO, WARNING, ERROR...)
    # %(name)       → Module name (from __name__ in calling file)
    # %(message)s   → The actual log message
    fmt = "%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s"
    date_fmt = "%Y-%m-%d %H:%M:%S"
    formatter = logging.Formatter(fmt=fmt, datefmt=date_fmt)

    # ── File Handler (Rotating Daily Log) ───────────────────────────────────
    # TimedRotatingFileHandler creates a NEW log file every midnight.
    # Keeps the last 7 days of logs (backupCount=7).
    file_handler = SafeTimedRotatingFileHandler(
        filename=cfg.LOG_FILE,
        when="midnight",        # Rotate at midnight
        interval=1,             # Every 1 day
        backupCount=7,          # Keep 7 days of history
        encoding="utf-8",
        delay=True,
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # ── Console Handler (Terminal Output) ───────────────────────────────────
    # StreamHandler prints to the terminal so you can watch the agent run.
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger
