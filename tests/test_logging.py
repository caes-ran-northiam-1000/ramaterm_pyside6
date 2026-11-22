import logging
import logging.handlers
from pathlib import Path

import rot.core.logging as app_logging


def test_configure_logging_writes_structured_rotating_file(
    tmp_path: Path, monkeypatch
):
    target = tmp_path / "rot.log"
    logger = logging.getLogger(app_logging.LOGGER_NAME)
    original_handlers = list(logger.handlers)
    monkeypatch.setattr(app_logging, "log_path", lambda: target)
    monkeypatch.setattr(app_logging, "_configured", False)
    monkeypatch.setattr(app_logging, "_install_qt_handler", lambda: None)
    monkeypatch.setattr(app_logging, "_install_exception_hook", lambda: None)
    try:
        path = app_logging.configure_logging()
        app_logging.get_logger("test").info("hello %s", "world")
        for handler in logger.handlers:
            handler.flush()

        text = target.read_text(encoding="utf-8")
        assert path == target
        assert "INFO rot.test: hello world" in text
        assert "Logging started:" in text
        handler = next(
            item
            for item in logger.handlers
            if isinstance(item, logging.handlers.RotatingFileHandler)
        )
        assert handler.maxBytes == 2 * 1024 * 1024
        assert handler.backupCount == 3
    finally:
        for handler in list(logger.handlers):
            if handler not in original_handlers:
                logger.removeHandler(handler)
                handler.close()
        for handler in original_handlers:
            logger.addHandler(handler)
