"""Structured application logging with a bounded rotating file and Qt capture."""
from __future__ import annotations

import logging
import logging.handlers
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QStandardPaths

LOGGER_NAME = "rot"
_MAX_BYTES = 2 * 1024 * 1024
_BACKUPS = 3
_configured = False


def log_directory() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Logs" / "Rama Open Terminal"
    root = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    return Path(root) / "logs"


def log_path() -> Path:
    return log_directory() / "rot.log"


def configure_logging(level: int = logging.INFO) -> Path:
    """Install console, rotating-file, Qt-message, and exception logging once."""
    global _configured
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if _configured:
        return path
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    logger.propagate = False
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler = logging.handlers.RotatingFileHandler(
        path, maxBytes=_MAX_BYTES, backupCount=_BACKUPS, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)
    _install_exception_hook()
    _install_qt_handler()
    _configured = True
    logger.info("Logging started: %s", path)
    return path


def get_logger(name: str = "") -> logging.Logger:
    return logging.getLogger(f"{LOGGER_NAME}.{name}" if name else LOGGER_NAME)


def _install_exception_hook() -> None:
    previous = sys.excepthook

    def handle(exc_type, exc_value, exc_traceback) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            previous(exc_type, exc_value, exc_traceback)
            return
        get_logger("uncaught").critical(
            "Unhandled exception\n%s",
            "".join(traceback.format_exception(exc_type, exc_value, exc_traceback)),
        )
        previous(exc_type, exc_value, exc_traceback)

    sys.excepthook = handle


def _install_qt_handler() -> None:
    from PySide6.QtCore import QtMsgType, qInstallMessageHandler

    levels = {
        QtMsgType.QtDebugMsg: logging.DEBUG,
        QtMsgType.QtInfoMsg: logging.INFO,
        QtMsgType.QtWarningMsg: logging.WARNING,
        QtMsgType.QtCriticalMsg: logging.ERROR,
        QtMsgType.QtFatalMsg: logging.CRITICAL,
    }

    def handle(mode, _context, message) -> None:
        get_logger("qt").log(levels.get(mode, logging.INFO), "%s", message)

    qInstallMessageHandler(handle)
