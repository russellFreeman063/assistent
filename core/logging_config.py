
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


APP_LOGGER_NAME = "voice_assistant"

_file_handler = None
_console_handler = None


def set_logging_enabled(enabled: bool):
    """Включение или отключение диагностического журналирования."""

    global _file_handler, _console_handler

    app_logger = logging.getLogger(APP_LOGGER_NAME)

    if enabled:
        if _file_handler is not None:
            return

        project_dir = Path(__file__).resolve().parent.parent
        log_dir = project_dir / "logs"
        log_file = log_dir / "app.log"

        log_dir.mkdir(parents=True, exist_ok=True)

        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )

        _file_handler = RotatingFileHandler(
            log_file,
            maxBytes=2_000_000,
            backupCount=3,
            encoding="utf-8"
        )
        _file_handler.setFormatter(formatter)
        _file_handler.setLevel(logging.INFO)

        _console_handler = logging.StreamHandler()
        _console_handler.setFormatter(formatter)
        _console_handler.setLevel(logging.ERROR)

        app_logger.setLevel(logging.INFO)
        app_logger.propagate = False

        app_logger.addHandler(_file_handler)
        app_logger.addHandler(_console_handler)

        app_logger.info("Диагностическое журналирование включено")

    else:
        if _file_handler is not None:
            app_logger.removeHandler(_file_handler)
            _file_handler.close()
            _file_handler = None

        if _console_handler is not None:
            app_logger.removeHandler(_console_handler)
            _console_handler.close()
            _console_handler = None

        app_logger.setLevel(logging.NOTSET)
        app_logger.propagate = True
